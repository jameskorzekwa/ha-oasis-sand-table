"""Base entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import OasisCoordinator


class OasisEntity(CoordinatorEntity[OasisCoordinator]):
    """An entity of the table."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: OasisCoordinator, key: str) -> None:
        """Initialize."""
        super().__init__(coordinator)
        device_id = coordinator.config_entry.unique_id
        self._attr_translation_key = key
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(device_id))},
            name=coordinator.config_entry.title,
            manufacturer="Grounded Labs",
            model="Oasis Mini (community firmware)",
            sw_version=coordinator.data.status.get("fw"),
            configuration_url=f"http://{coordinator.client.host}/",
        )
