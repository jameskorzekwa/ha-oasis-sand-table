"""Sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import PERCENTAGE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OasisConfigEntry, OasisCoordinator, OasisData
from .entity import OasisEntity

PARALLEL_UPDATES = 0
ACTIVITIES = [
    "idle",
    "waiting",
    "homing",
    "moving",
    "erasing",
    "drawing",
    "paused",
    "stopping",
    "fault",
]


@dataclass(frozen=True, kw_only=True)
class OasisSensorDescription(SensorEntityDescription):
    """Describes a sensor."""

    value: Callable[[OasisData], str | float | None]


SENSORS = (
    OasisSensorDescription(
        key="activity",
        device_class=SensorDeviceClass.ENUM,
        options=ACTIVITIES,
        value=lambda data: data.activity,
    ),
    OasisSensorDescription(
        key="current_drawing", value=lambda data: data.drawing_title
    ),
    OasisSensorDescription(
        key="progress",
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
        value=lambda data: (
            round(data.status.get("progress", 0) * 100, 1) if data.busy else None
        ),
    ),
    OasisSensorDescription(
        key="time_remaining",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value=lambda data: data.status.get("eta_s") or None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(OasisSensor(entry.runtime_data, desc) for desc in SENSORS)


class OasisSensor(OasisEntity, SensorEntity):
    """A sensor."""

    entity_description: OasisSensorDescription

    def __init__(
        self, coordinator: OasisCoordinator, description: OasisSensorDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> str | float | None:
        """Return the value."""
        return self.entity_description.value(self.coordinator.data)
