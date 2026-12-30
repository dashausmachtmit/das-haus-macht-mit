"""Lets the tests run on Home Assistant before 2026.12, where the official test package did not exist yet."""

import sys

import pytest_homeassistant_custom_component.common as common
import pytest_homeassistant_custom_component.test_util.aiohttp as aiohttp

sys.modules[f"{__name__}.common"] = common
sys.modules[f"{__name__}.test_util"] = sys.modules["pytest_homeassistant_custom_component.test_util"]
sys.modules[f"{__name__}.test_util.aiohttp"] = aiohttp
