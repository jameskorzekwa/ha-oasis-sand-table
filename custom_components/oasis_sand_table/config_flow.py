"""Config flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import OasisClient, OasisConnectionError, OasisInvalidDevice
from .const import DOMAIN

TITLE = "Oasis sand table"


class OasisConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a table by address or discovery."""

    VERSION = 1

    _host: str

    async def _probe(self, host: str) -> tuple[str | None, str | None]:
        """Return (device id, error)."""
        client = OasisClient(async_get_clientsession(self.hass), host)
        try:
            return (await client.status())["device_id"], None
        except OasisConnectionError:
            return None, "cannot_connect"
        except OasisInvalidDevice:
            return None, "invalid_device"

    def _form(self, step: str, host: str, error: str | None) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({vol.Required(CONF_HOST, default=host): str}),
            errors={"base": error} if error else {},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address."""
        host, error = "oasis.local", None
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            device_id, error = await self._probe(host)
            if device_id:
                await self.async_set_unique_id(device_id, raise_on_progress=False)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(title=TITLE, data={CONF_HOST: host})
        return self._form("user", host, error)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address."""
        entry = self._get_reconfigure_entry()
        host, error = entry.data[CONF_HOST], None
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            device_id, error = await self._probe(host)
            if device_id:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_mismatch(reason="different_device")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host}
                )
        return self._form("reconfigure", host, error)

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Handle a table announcing itself; this also follows address changes."""
        self._host = discovery_info.host
        device_id, error = await self._probe(self._host)
        if not device_id:
            return self.async_abort(reason=error or "invalid_device")
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})
        self.context["title_placeholders"] = {"name": TITLE}
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm a discovered table."""
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={CONF_HOST: self._host})
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm", description_placeholders={"host": self._host}
        )
