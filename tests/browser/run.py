"""Click through the integration in a real, freshly installed Home Assistant.

Usage, from the folder that holds custom_components:
python tests/browser/run.py [folder for screenshots and logs]

Starts the Home Assistant of the current environment in a temporary folder, sets
up a small house, opens the sidebar view in Chromium, takes over a plan and
removes it again. If the package with the modules lies next to the integration,
it is opened as well. Everything here is made up, including the signing keys.
"""

import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "browser-result").resolve()
PORT = int(os.environ.get("HA_PORT", "8199"))
URL = f"http://127.0.0.1:{PORT}"
PASSWORD = "only-for-this-test"
DOMAIN = "haus_macht_mit"
PANEL = "haus-macht-mit-panel "
MODULES = "haus_macht_mit_module"
WITH_MODULES = (ROOT / "custom_components" / MODULES).is_dir()

ROOMS = {
    "Küche": 0,
    "Wohnzimmer": 0,
    "Flur": 0,
    "Schlafzimmer": 1,
    "Bad": 1,
}

LIGHTS = '''"""Made-up lights."""

from homeassistant.components.light import ColorMode, LightEntity


async def async_setup_platform(hass, config, add, discovery_info=None):
    add([Light(name) for name in ("Küche", "Wohnzimmer", "Flur", "Schlafzimmer", "Bad")])


class Light(LightEntity):
    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_brightness = 200
    _attr_is_on = False

    def __init__(self, name):
        self._attr_name = f"{name} Licht"
        self._attr_unique_id = name

    async def async_turn_on(self, **kwargs):
        self._attr_is_on = True
        self._attr_brightness = kwargs.get("brightness", self._attr_brightness)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs):
        self._attr_is_on = False
        self.async_write_ha_state()
'''

failed = []


def check(name, result):
    """Note a result and go on."""
    print("ok  " if result else "FAIL", name, flush=True)
    if not result:
        failed.append(name)


def call(method, path, data=None, token=None, form=False, upload=None):
    """Send one request to Home Assistant."""
    head = {"Authorization": f"Bearer {token}"} if token else {}
    if upload is not None:
        head["Content-Type"] = "multipart/form-data; boundary=----x"
        body = (
            b'------x\r\nContent-Disposition: form-data; name="file"; '
            b'filename="plan.json"\r\nContent-Type: application/json\r\n\r\n'
            + upload
            + b"\r\n------x--\r\n"
        )
    elif form:
        body = urllib.parse.urlencode(data).encode()
    else:
        head["Content-Type"] = "application/json"
        body = None if data is None else json.dumps(data).encode()
    request = urllib.request.Request(URL + path, body, head, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as err:
        raise AssertionError(f"{path}: {err.code} {err.read()[:500]}") from err


def token_for(code):
    """Exchange a code for tokens in the form the frontend stores."""
    tokens = call(
        "POST",
        "/auth/token",
        {"grant_type": "authorization_code", "code": code, "client_id": f"{URL}/"},
        form=True,
    )
    return {
        **tokens,
        "hassUrl": URL,
        "clientId": f"{URL}/",
        "expires": int(time.time() * 1000) + tokens["expires_in"] * 1000,
    }


def login(user):
    """Log in the way the login page does."""
    flow = call(
        "POST",
        "/auth/login_flow",
        {
            "client_id": f"{URL}/",
            "handler": ["homeassistant", None],
            "redirect_uri": f"{URL}/",
        },
    )
    done = call(
        "POST",
        f"/auth/login_flow/{flow['flow_id']}",
        {"client_id": f"{URL}/", "username": user, "password": PASSWORD},
    )
    return token_for(done["result"])


def make_plan(key):
    """Two automations, one script and one helper, signed with a throwaway key."""

    def signed(kind, *content):
        text = json.dumps([4, kind, *content], ensure_ascii=False)
        return {
            "def": text,
            "sig": base64.b64encode(key.sign(text.encode())).decode(),
        }

    scripts = {
        "licht_aus": (
            "Skript",
            "Testlicht aus",
            {
                "alias": "Testlicht aus",
                "sequence": [
                    {
                        "action": "light.turn_off",
                        "target": {"entity_id": "light.flur_licht"},
                    }
                ],
            },
        ),
        "abends_an": (
            "Automation",
            "Flur: abends Licht an",
            {
                "alias": "Flur: abends Licht an",
                "triggers": [{"trigger": "time", "at": "18:00:00"}],
                "conditions": [
                    {
                        "condition": "state",
                        "entity_id": "input_boolean.testurlaub",
                        "state": "off",
                    }
                ],
                "actions": [
                    {
                        "action": "light.turn_on",
                        "target": {"entity_id": "light.flur_licht"},
                    }
                ],
            },
        ),
        "nachts_aus": (
            "Automation",
            "Flur: nachts Licht aus",
            {
                "alias": "Flur: nachts Licht aus",
                "triggers": [{"trigger": "time", "at": "23:00:00"}],
                "actions": [{"action": "script.licht_aus"}],
            },
        ),
    }
    return {
        "art": "das-haus-macht-mit-plan",
        "v": 1,
        "name": "Mein Haus",
        "erzeugt": "2026-12-30",
        "projekte": [
            {
                "n": 4,
                "titel": "Test",
                "inst": [
                    {
                        "id": "ab12",
                        "name": "Flur",
                        "felder": [],
                        "helfer": [
                            {
                                "typ": "Schalter",
                                "name": "Testurlaub",
                                "id": "input_boolean.testurlaub",
                            }
                        ],
                        "skripte": [
                            {
                                "f": file,
                                "name": name,
                                **signed(
                                    "skript",
                                    kind,
                                    yaml.safe_dump(
                                        text, allow_unicode=True, sort_keys=False
                                    ),
                                ),
                            }
                            for file, (kind, name, text) in scripts.items()
                        ],
                    }
                ],
            }
        ],
    }


def prepare(config, key):
    """Write a configuration with the integration and the made-up devices."""
    components = config / "custom_components"
    shutil.copytree(
        ROOT / "custom_components" / DOMAIN,
        components / DOMAIN,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    # The plan of this test is signed with a key that exists only right now.
    const = components / DOMAIN / "const.py"
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    text, count = re.subn(
        r'VORLAGEN_SCHLUESSEL = "[0-9a-f]{64}"',
        f'VORLAGEN_SCHLUESSEL = "{public}"',
        const.read_text(),
    )
    assert count == 1
    const.write_text(text)

    if WITH_MODULES:
        shutil.copytree(
            ROOT / "custom_components" / MODULES,
            components / MODULES,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        keys = components / MODULES / "freischaltung" / "schluessel.py"
        text, count = re.subn(
            r"(\nOEFFENTLICH: dict\[int, str\] = \{)",
            rf'\1\n    9: "{public}",',
            keys.read_text(),
        )
        assert count == 1
        keys.write_text(text)

    house = components / "testhouse"
    house.mkdir()
    (house / "__init__.py").write_text("")
    (house / "light.py").write_text(LIGHTS)
    (house / "manifest.json").write_text(
        json.dumps(
            {
                "domain": "testhouse",
                "name": "Test house",
                "version": "1.0.0",
                "codeowners": [],
                "documentation": "https://example.com",
                "iot_class": "calculated",
            }
        )
    )
    (config / "configuration.yaml").write_text(
        "default_config:\n"
        f"http:\n  server_port: {PORT}\n"
        "automation: !include automations.yaml\n"
        "script: !include scripts.yaml\n"
        "light:\n  - platform: testhouse\n"
    )
    (config / "automations.yaml").write_text(
        "- id: own\n  alias: My own\n  triggers: []\n  actions: []\n"
    )
    (config / "scripts.yaml").write_text("")


def start(config, log):
    """Start Home Assistant and wait until it answers."""
    hass = Path(sys.executable).with_name("hass")
    process = subprocess.Popen(
        [hass, "-c", config], stdout=log, stderr=subprocess.STDOUT
    )
    for _ in range(600):
        assert process.poll() is None, "Home Assistant stopped"
        try:
            with urllib.request.urlopen(f"{URL}/manifest.json", timeout=2):
                break
        except OSError:
            time.sleep(1)
    else:
        raise AssertionError("Home Assistant did not start")
    return process


def stop(process):
    """Stop Home Assistant like a shutdown does."""
    process.terminate()
    try:
        process.wait(60)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def wait_running(token):
    """Wait until everything is loaded."""
    for _ in range(300):
        if call("GET", "/api/config", token=token)["state"] == "RUNNING":
            return
        time.sleep(1)
    raise AssertionError("Home Assistant did not finish starting")


def set_up():
    """Create the owner and add the integration."""
    code = call(
        "POST",
        "/api/onboarding/users",
        {
            "client_id": f"{URL}/",
            "name": "Anna",
            "username": "anna",
            "password": PASSWORD,
            "language": "de",
        },
    )["auth_code"]
    token = token_for(code)["access_token"]
    call("POST", "/api/onboarding/core_config", {}, token)
    call("POST", "/api/onboarding/analytics", {}, token)
    call(
        "POST",
        "/api/onboarding/integration",
        {"client_id": f"{URL}/", "redirect_uri": f"{URL}/"},
        token,
    )
    wait_running(token)
    flows = "/api/config/config_entries/flow"
    flow = call("POST", flows, {"handler": DOMAIN}, token)
    check("menu of the setup", "house" in flow["menu_options"])
    done = call("POST", f"{flows}/{flow['flow_id']}", {"next_step_id": "house"}, token)
    check("integration added", done["type"] == "create_entry")
    if WITH_MODULES:
        flow = call("POST", flows, {"handler": MODULES}, token)
        done = call("POST", f"{flows}/{flow['flow_id']}", {}, token)
        check("modules added", done["type"] == "create_entry")
    return token


def take_over(token, plan):
    """Hand over the plan in the setup dialog."""
    entry = next(
        x["entry_id"]
        for x in call("GET", "/api/config/config_entries/entry", token=token)
        if x["domain"] == DOMAIN
    )
    flows = "/api/config/config_entries/flow"
    flow = call("POST", flows, {"handler": DOMAIN, "entry_id": entry}, token)
    path = f"{flows}/{flow['flow_id']}"
    call("POST", path, {"next_step_id": "file"}, token)
    file = call(
        "POST", "/api/file_upload", token=token, upload=json.dumps(plan).encode()
    )
    step = call("POST", path, {"file": file["file_id"]}, token)
    check("signed plan accepted", step.get("step_id") == "projects")
    done = call("POST", path, {"projects": ["4"]}, token)
    check("plan stored", done.get("reason") == "plan_ready")


def open_page(browser, path, width=1360, height=900):
    """Open the frontend logged in and collect errors."""
    context = browser.new_context(
        viewport={"width": width, "height": height}, locale="de-DE"
    )
    context.add_init_script(
        f"localStorage.setItem('hassTokens', {json.dumps(json.dumps(login('anna')))});"
        "localStorage.setItem('selectedLanguage', '\"de\"');"
    )
    page = context.new_page()
    page.problems = []
    page.on("pageerror", lambda err: page.problems.append(str(err)))
    page.goto(URL + path)
    page.locator(PANEL + "main").wait_for(timeout=120_000)
    # Home Assistant wants its new network settings confirmed once.
    page.wait_for_timeout(1500)
    question = page.get_by_text("Bestätigen", exact=True)
    if question.count():
        question.first.click()
        page.wait_for_timeout(1500)
    return page


def ws(page, message):
    """Send a WebSocket command as the logged-in user."""
    return page.evaluate(
        "m => document.querySelector('home-assistant').hass.callWS(m)", message
    )


def states(page):
    """Return all states."""
    return page.evaluate(
        "() => Object.fromEntries(Object.entries("
        "document.querySelector('home-assistant').hass.states)"
        ".map(([k, v]) => [k, [v.state, v.attributes.id]]))"
    )


def until(condition, seconds=30):
    """Wait for something to become true."""
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.3)
    return False


def furnish(page):
    """Create floors and rooms and put the lights in."""
    for area in ws(page, {"type": "config/area_registry/list"}):
        ws(
            page,
            {"type": "config/area_registry/delete", "area_id": area["area_id"]},
        )
    floors = {
        level: ws(
            page,
            {"type": "config/floor_registry/create", "name": name, "level": level},
        )["floor_id"]
        for level, name in ((0, "Erdgeschoss"), (1, "Obergeschoss"))
    }
    entities = ws(page, {"type": "config/entity_registry/list"})
    for room, level in ROOMS.items():
        area = ws(
            page,
            {
                "type": "config/area_registry/create",
                "name": room,
                "floor_id": floors[level],
            },
        )
        light = next(
            x["entity_id"]
            for x in entities
            if x["platform"] == "testhouse"
            and (x["name"] or x["original_name"]) == f"{room} Licht"
        )
        ws(
            page,
            {
                "type": "config/entity_registry/update",
                "entity_id": light,
                "area_id": area["area_id"],
            },
        )


def house(browser):
    """Look at the house and switch a light, on a computer and on a phone."""
    page = open_page(browser, "/mein-haus")
    furnish(page)
    page.reload()
    rooms = page.locator(PANEL + ".rk")
    check("all rooms", until(lambda: rooms.count() == len(ROOMS), 60))
    check("3D view", until(lambda: page.locator(PANEL + "canvas").count() > 0, 60))
    page.locator(PANEL + ".la[data-id=bad]").click()
    check("switching", until(lambda: states(page)["light.bad_licht"][0] == "on"))
    page.evaluate(
        "() => document.querySelector('home-assistant').hass.callService("
        "'light', 'turn_off', {entity_id: 'light.bad_licht'})"
    )
    button = page.locator(PANEL + ".la[data-id=bad]")
    check(
        "change from outside arrives",
        until(lambda: button.get_attribute("aria-pressed") == "false"),
    )
    page.screenshot(path=OUT / "house.png")
    check(f"no errors on the page {page.problems[:3]}", not page.problems)
    page.context.close()

    page = open_page(browser, "/mein-haus", 390, 844)
    rooms = page.locator(PANEL + ".rk")
    check("all rooms on a phone", until(lambda: rooms.count() == len(ROOMS), 60))
    width = page.evaluate("() => document.documentElement.scrollWidth")
    check("fits a phone", width <= 390)
    page.screenshot(path=OUT / "phone.png")
    page.context.close()


def modules(browser, key, config):
    """Unlock the modules with a throwaway key and open each of them."""
    path = config / "custom_components" / MODULES / "freischaltung" / "schluessel.py"
    spec = importlib.util.spec_from_file_location("keys", path)
    keys = sys.modules["keys"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(keys)
    content = bytes([1, 0, 9, 1, 1, 105]) + b"abcdefghij"
    text = keys.formatieren(content + key.sign(keys.KONTEXT + content))

    names = ("familie", "ansagen", "zustand", "mappe")
    page = open_page(browser, "/mein-haus")
    tabs = {name: page.locator(PANEL + f"nav [data-a={name}]") for name in names}
    check("modules closed without a key", tabs["familie"].count() == 0)
    page.locator(PANEL + "nav [data-a=einrichten]").click()
    page.locator(PANEL + "[data-a=tab][data-id=module]").click()
    page.locator(PANEL + "[data-f=frk]").fill(text)
    page.locator(PANEL + "[data-f=fre]").click()
    check("modules open", until(lambda: all(x.count() for x in tabs.values())))
    seen = set()
    for name, tab in tabs.items():
        tab.click()
        page.wait_for_timeout(2500)
        seen.add(page.locator(PANEL + "main").inner_text())
        page.screenshot(path=OUT / f"{name}.png")
    check("every module has its own page", len(seen) == 4 and min(map(len, seen)) > 40)

    page.locator(PANEL + "nav [data-a=familie]").click()
    page.locator(PANEL + "#faek").fill("3 Äpfel")
    page.locator(PANEL + "[data-form=ek] button").click()
    items = page.locator(PANEL + ".ekl")
    check("shopping list", until(lambda: "Äpfel" in items.first.inner_text()))
    check(f"no errors in the modules {page.problems[:3]}", not page.problems)
    page.context.close()


def confirm(page):
    """Tick the box, start and wait for the end."""
    page.locator(PANEL + "[data-y=plok]").check()
    page.locator(PANEL + "[data-a=pllos]").click()
    page.locator(PANEL + "[role=status].folge, [role=status].warn").first.wait_for(
        timeout=180_000
    )
    return page.locator(PANEL + "main").inner_text()


def create_and_remove(browser, config):
    """Create what the plan holds, look at the files, remove it again."""

    def files():
        return (
            yaml.safe_load((config / "automations.yaml").read_text()) or [],
            yaml.safe_load((config / "scripts.yaml").read_text()) or {},
        )

    before = files()
    page = open_page(browser, "/mein-haus/plan")
    ready = page.locator(PANEL + "[data-a=pllos]")
    check("list of changes", until(lambda: ready.count() == 1, 60))
    check("nothing without the tick", ready.is_disabled())
    check("still nothing written", files() == before)
    page.screenshot(path=OUT / "plan.png")
    text = confirm(page)
    page.screenshot(path=OUT / "created.png")
    check("created", "Fertig." in text)
    automations, scripts = files()
    new = [x for x in automations if str(x["id"]).startswith("hmm_")]
    check("two automations", len(new) == 2)
    check("one script", list(scripts) == ["licht_aus"])
    now = states(page)
    check("helper", now.get("input_boolean.testurlaub", [""])[0] == "off")
    found = {i: state for state, i in now.values() if (i or "").startswith("hmm_")}
    check("new ones are off", len(found) == 2 and set(found.values()) == {"off"})
    check("own automation untouched", before[0][0] in automations)

    page.locator(PANEL + "[data-a=plweg]").click()
    page.locator(PANEL + "[data-y=plok]").wait_for()
    text = confirm(page)
    page.screenshot(path=OUT / "removed.png")
    check("removed", "ist entfernt" in text)
    check("files as before", files() == before)
    left = states(page)
    check(
        "nothing left",
        "input_boolean.testurlaub" not in left
        and not any((i or "").startswith("hmm_") for _, i in left.values()),
    )
    check(f"no errors on the page {page.problems[:3]}", not page.problems)
    page.context.close()


def main():
    """Run everything once, with a restart in between."""
    OUT.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder,
        (OUT / "home-assistant.txt").open("w") as log,
    ):
        config = Path(folder)
        prepare(config, key)
        process = start(config, log)
        try:
            token = set_up()
            version = call("GET", "/api/config", token=token)["version"]
            print("Home Assistant", version, flush=True)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
                )
                house(browser)
                if WITH_MODULES:
                    modules(browser, key, config)
                take_over(token, make_plan(key))
                stop(process)
                process = start(config, log)
                wait_running(login("anna")["access_token"])
                create_and_remove(browser, config)
                browser.close()
        finally:
            stop(process)
    lines = (OUT / "home-assistant.txt").read_text().splitlines()
    ours = [
        x
        for x in lines
        if DOMAIN in x
        and re.search(r"ERROR|WARNING", x)
        and "has not been tested by Home Assistant" not in x
    ]
    check(f"log is clean {ours[:5]}", not ours)
    print(f"{len(failed)} failed", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
