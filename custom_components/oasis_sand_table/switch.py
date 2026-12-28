"""Switches."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OasisConfigEntry, OasisCoordinator
from .entity import OasisEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class OasisSwitchDescription(SwitchEntityDescription):
    """Describes a switch."""

    field: str
    path: str
    param: str


SWITCHES = (
    OasisSwitchDescription(
        key="continuous_drawing", field="auto", path="/auto", param="on"
    ),
    OasisSwitchDescription(
        key="draw_at_power_up",
        field="auto_boot",
        path="/auto",
        param="boot",
        entity_category=EntityCategory.CONFIG,
    ),
    OasisSwitchDescription(
        key="erase_first",
        field="erase_first",
        path="/cfg",
        param="erase_first",
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switches."""
    async_add_entities(OasisSwitch(entry.runtime_data, desc) for desc in SWITCHES)


class OasisSwitch(OasisEntity, SwitchEntity):
    """A switch."""

    entity_description: OasisSwitchDescription

    def __init__(
        self, coordinator: OasisCoordinator, description: OasisSwitchDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        """Return the state."""
        return bool(self.coordinator.data.status.get(self.entity_description.field))

    async def _set(self, value: int) -> None:
        desc = self.entity_description
        await self.coordinator.async_command(desc.path, **{desc.param: value})

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on."""
        await self._set(1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._set(0)
