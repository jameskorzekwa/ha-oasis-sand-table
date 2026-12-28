"""Polls the table."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import Drawing, OasisClient, OasisCommandError, OasisError
from .const import DOMAIN, DRAWINGS_INTERVAL, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type OasisConfigEntry = ConfigEntry[OasisCoordinator]


@dataclass(frozen=True, slots=True)
class OasisData:
    """One poll of the table."""

    status: dict[str, Any]
    drawings: tuple[Drawing, ...]

    @property
    def busy(self) -> bool:
        """Return True while the table is moving."""
        return self.status["state"] != "idle"

    @property
    def paused(self) -> bool:
        """Return True while a drawing is paused."""
        return self.busy and bool(self.status.get("paused"))

    @property
    def ready(self) -> bool:
        """Return True when the table knows its position and can draw."""
        return bool(self.status["homed"]) and not self.status.get("fault")

    @property
    def activity(self) -> str:
        """Return what the table is doing."""
        status = self.status
        if status.get("fault") or status.get("home_err"):
            return "fault"
        if not self.busy:
            return "waiting" if status.get("auto") else "idle"
        if self.paused:
            return "paused"
        if status["state"] == "drawing" and self._now.startswith("erase"):
            return "erasing"
        if status["state"] == "moving" and status.get("job") == "home":
            return "homing"
        return status["state"]

    @property
    def _now(self) -> str:
        return str(status) if (status := self.status.get("now")) else ""

    @property
    def drawing_title(self) -> str | None:
        """Return the current drawing, or the last one."""
        if not (now := self._now):
            return None
        if now.startswith("erase"):
            return "Erasing"
        for drawing in self.drawings:
            if drawing.name == now:
                return drawing.title
        # Designs made by the table are described like "bloom n=7 d=0.34".
        return now.split(" ")[0].capitalize() if "=" in now else now


class OasisCoordinator(DataUpdateCoordinator[OasisData]):
    """Fetch the status, and now and then the list of drawings."""

    config_entry: OasisConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: OasisConfigEntry, client: OasisClient
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.selected: str | None = None
        self._drawings: tuple[Drawing, ...] = ()
        self._drawings_at: datetime | None = None

    async def _async_update_data(self) -> OasisData:
        try:
            status = await self.client.status()
            if status["device_id"] != self.config_entry.unique_id:
                raise UpdateFailed("A different table answered at this address")
            now = dt_util.utcnow()
            if (
                self._drawings_at is None
                or now - self._drawings_at >= DRAWINGS_INTERVAL
            ):
                self._drawings = tuple(await self.client.drawings())
                self._drawings_at = now
        except OasisError as err:
            raise UpdateFailed(str(err)) from err
        return OasisData(status, self._drawings)

    async def async_command(self, path: str, **params: str | int) -> None:
        """Send a command, show the table's reason if it refuses, then refresh."""
        try:
            await self.client.command(path, **params)
        except OasisCommandError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="refused",
                translation_placeholders={"reason": str(err)},
            ) from err
        except OasisError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from err
        await self.async_request_refresh()
