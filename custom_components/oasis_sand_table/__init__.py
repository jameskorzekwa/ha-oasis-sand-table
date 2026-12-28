"""Control an Oasis sand table that runs the WillyGarage community firmware."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import OasisClient
from .coordinator import OasisConfigEntry, OasisCoordinator

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: OasisConfigEntry) -> bool:
    """Set up a table."""
    client = OasisClient(async_get_clientsession(hass), entry.data[CONF_HOST])
    coordinator = OasisCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: OasisConfigEntry) -> bool:
    """Unload a table."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
