"""Client for the table's local HTTP API (WillyGarage/oasis-sand-table firmware)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

TIMEOUT = ClientTimeout(total=10)


class OasisError(Exception):
    """Base error."""


class OasisConnectionError(OasisError):
    """The table did not answer."""


class OasisInvalidDevice(OasisError):
    """Something answered, but it is not a table running this firmware."""


class OasisCommandError(OasisError):
    """The table refused a command; the message is the table's own reason."""


@dataclass(frozen=True, slots=True)
class Drawing:
    """A drawing stored on the table."""

    name: str
    title: str
    minutes: int | None = None


class OasisClient:
    """Talk to one table. Its web server handles one request at a time."""

    def __init__(self, session: ClientSession, host: str) -> None:
        """Initialize."""
        self._session = session
        self.host = host
        self._lock = asyncio.Lock()

    async def _get(self, path: str, params: dict[str, str] | None = None) -> str:
        async with self._lock:
            try:
                async with self._session.get(
                    f"http://{self.host}{path}", params=params, timeout=TIMEOUT
                ) as response:
                    body = await response.text()
                    status = response.status
            except (ClientError, TimeoutError, ValueError) as err:
                raise OasisConnectionError(str(err) or type(err).__name__) from err
        if status >= 400:
            raise OasisCommandError(body.strip()[:200] or f"HTTP {status}")
        return body

    async def _get_json(self, path: str) -> Any:
        body = await self._get(path)
        try:
            return json.loads(body)
        except ValueError as err:
            raise OasisInvalidDevice("The answer was not JSON") from err

    async def status(self) -> dict[str, Any]:
        """Return the table's status."""
        try:
            data = await self._get_json("/status")
        except OasisCommandError as err:
            raise OasisInvalidDevice(str(err)) from err
        if not isinstance(data, dict) or not {
            "device_id",
            "state",
            "homed",
            "led_mode",
        } <= set(data):
            raise OasisInvalidDevice("Not an Oasis table with the community firmware")
        return data

    async def drawings(self) -> list[Drawing]:
        """Return the drawings stored on the table."""
        data = await self._get_json("/patterns")
        if not isinstance(data, list):
            raise OasisInvalidDevice("The drawing list was not a list")
        seen: set[str] = set()
        result = []
        for item in data:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            name = str(item["name"])
            title = str(item.get("title") or name)
            if title in seen:
                title = f"{title} ({name})"
            seen.add(title)
            result.append(Drawing(name, title, item.get("minutes")))
        return result

    async def command(self, path: str, **params: str | int) -> str:
        """Send a command and return the table's reply."""
        return (
            await self._get(path, {key: str(value) for key, value in params.items()})
        ).strip()
