"""Binary sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OasisConfigEntry, OasisCoordinator
from .entity import OasisEntity

PARALLEL_UPDATES = 0
FAULTS = {1: "The arm slipped", 2: "The arm stalled"}
HOME_ERRORS = {1: "The arm sensor was not found", 2: "The arm sensor is stuck on"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    async_add_entities(
        [OasisProblem(entry.runtime_data), OasisHomed(entry.runtime_data)]
    )


class OasisProblem(OasisEntity, BinarySensorEntity):
    """On after a motor fault or a failed search for home."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: OasisCoordinator) -> None:
        """Initialize."""
        super().__init__(coordinator, "problem")

    @property
    def is_on(self) -> bool:
        """Return True on a fault."""
        return self.coordinator.data.activity == "fault"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the reason."""
        status = self.coordinator.data.status
        return {
            "reason": FAULTS.get(status.get("fault", 0))
            or HOME_ERRORS.get(status.get("home_err", 0))
        }


class OasisHomed(OasisEntity, BinarySensorEntity):
    """On while the table knows where its arm is."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: OasisCoordinator) -> None:
        """Initialize."""
        super().__init__(coordinator, "homed")

    @property
    def is_on(self) -> bool:
        """Return True when homed."""
        return bool(self.coordinator.data.status["homed"])
