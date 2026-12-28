"""Shared fixtures: a fake table served through Home Assistant's mocked session."""

from __future__ import annotations

import json
import re
from copy import deepcopy

import pytest
from homeassistant.const import CONF_HOST
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.oasis_sand_table.const import DOMAIN

HOST = "192.0.2.10"
DEVICE_ID = "0123456789abcdef01234567"
STATUS = {
    "fw": "v8.17",
    "state": "idle",
    "job": "none",
    "progress": 1.0,
    "homed": 1,
    "home_err": 0,
    "fault": 0,
    "paused": 0,
    "auto": 0,
    "auto_boot": 0,
    "auto_hold": 600,
    "led_mode": 9,
    "led_b": 140,
    "led_c": "ffb060",
    "device_id": DEVICE_ID,
    "now": "",
    "eta_s": 0,
    "erase_first": 1,
    "queue": [],
}
DRAWINGS = [
    {"name": "rose_7_3", "title": "Seven-petal rose", "minutes": 4},
    {"name": "galaxy", "title": "Galaxy", "minutes": 14},
]


class FakeTable:
    """Answers like the firmware and records the commands it gets."""

    def __init__(self) -> None:
        """Initialize."""
        self.status = deepcopy(STATUS)
        self.drawings = deepcopy(DRAWINGS)
        self.commands: list[tuple[str, dict[str, str]]] = []
        self.refuse: str | None = None
        self.error: Exception | None = None

    async def handle(self, method, url, data) -> AiohttpClientMockResponse:
        """Answer one request."""
        if self.error:
            raise self.error

        def answer(text: str, status: int = 200) -> AiohttpClientMockResponse:
            return AiohttpClientMockResponse(method, url, status, text=text)

        if url.path == "/status":
            return answer(json.dumps(self.status))
        if url.path == "/patterns":
            return answer(json.dumps(self.drawings))
        self.commands.append((url.path, dict(url.query)))
        if self.refuse:
            return answer(self.refuse + "\n", 409)
        return answer("ok\n")


@pytest.fixture(autouse=True)
def _auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load this integration in every test."""


@pytest.fixture
def table(aioclient_mock) -> FakeTable:
    """Return a fake table answering on every path."""
    fake = FakeTable()
    aioclient_mock.get(re.compile(r"^http://192\.0\.2\."), side_effect=fake.handle)
    return fake


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    """Return a config entry."""
    result = MockConfigEntry(
        domain=DOMAIN,
        title="Oasis sand table",
        unique_id=DEVICE_ID,
        data={CONF_HOST: HOST},
    )
    result.add_to_hass(hass)
    return result


@pytest.fixture
async def setup(hass, table, entry) -> MockConfigEntry:
    """Set up the integration."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
