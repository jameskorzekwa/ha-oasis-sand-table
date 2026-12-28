"""How long a finished drawing stays on show in continuous mode."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OasisConfigEntry, OasisCoordinator
from .entity import OasisEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the number."""
    async_add_entities([OasisHoldTime(entry.runtime_data)])


class OasisHoldTime(OasisEntity, NumberEntity):
    """Minutes between drawings."""

    _attr_device_class = NumberDeviceClass.DURATION
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 1440
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coordinator: OasisCoordinator) -> None:
        """Initialize."""
        super().__init__(coordinator, "time_between_drawings")

    @property
    def native_value(self) -> float:
        """Return the minutes."""
        return self.coordinator.data.status.get("auto_hold", 0) / 60

    async def async_set_native_value(self, value: float) -> None:
        """Set the minutes."""
        await self.coordinator.async_command("/auto", hold=round(value * 60))
