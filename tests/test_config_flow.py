"""Config flow tests."""

from ipaddress import ip_address

import pytest
from aiohttp import ClientConnectionError
from homeassistant.config_entries import SOURCE_USER, SOURCE_ZEROCONF
from homeassistant.const import CONF_HOST
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from custom_components.oasis_sand_table.const import DOMAIN

from .conftest import DEVICE_ID, HOST


def _zeroconf(host: str) -> ZeroconfServiceInfo:
    return ZeroconfServiceInfo(
        ip_address=ip_address(host),
        ip_addresses=[ip_address(host)],
        port=80,
        hostname="oasis.local.",
        type="_http._tcp.local.",
        name="oasis._http._tcp.local.",
        properties={},
    )


async def test_user(hass, table) -> None:
    """A table is added by address."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: f" {HOST} "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: HOST}
    assert result["result"].unique_id == DEVICE_ID


@pytest.mark.parametrize("problem", ["cannot_connect", "invalid_device"])
async def test_user_errors_recover(hass, table, problem) -> None:
    """Errors are shown and the form can be sent again."""
    good = table.status
    if problem == "cannot_connect":
        table.error = ClientConnectionError()
    else:
        table.status = {"hello": "world"}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data={CONF_HOST: HOST}
    )
    assert result["errors"] == {"base": problem}
    table.error, table.status = None, good
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_zeroconf(hass, table) -> None:
    """A discovered table needs only a confirmation."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=_zeroconf(HOST)
    )
    assert result["step_id"] == "confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["data"] == {CONF_HOST: HOST}


async def test_zeroconf_new_address(hass, setup) -> None:
    """A known table that moved gets its new address."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=_zeroconf("192.0.2.77")
    )
    assert result["reason"] == "already_configured"
    assert setup.data[CONF_HOST] == "192.0.2.77"
    await hass.async_block_till_done()


async def test_zeroconf_something_else(hass, table) -> None:
    """Other devices called oasis are ignored."""
    table.status = {}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=_zeroconf(HOST)
    )
    assert result["reason"] == "invalid_device"


async def test_reconfigure(hass, setup, table) -> None:
    """The address can be changed, but not to another table."""
    result = await setup.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.78"}
    )
    assert result["reason"] == "reconfigure_successful"
    assert setup.data[CONF_HOST] == "192.0.2.78"
    await hass.async_block_till_done()
    table.status["device_id"] = "other"
    result = await setup.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.79"}
    )
    assert result["reason"] == "different_device"
