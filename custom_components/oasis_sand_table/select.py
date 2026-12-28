"""The drawing menu. Choosing a drawing does not start it."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .coordinator import OasisConfigEntry, OasisCoordinator
from .entity import OasisEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the menu."""
    async_add_entities([OasisDrawingSelect(entry.runtime_data)])


class OasisDrawingSelect(OasisEntity, SelectEntity, RestoreEntity):
    """Which drawing the Draw button starts."""

    def __init__(self, coordinator: OasisCoordinator) -> None:
        """Initialize."""
        super().__init__(coordinator, "drawing")

    async def async_added_to_hass(self) -> None:
        """Restore the choice."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) and last.state in self.options:
            await self.async_select_option(last.state)

    @property
    def options(self) -> list[str]:
        """Return the titles of the stored drawings."""
        return [drawing.title for drawing in self.coordinator.data.drawings]

    @property
    def current_option(self) -> str | None:
        """Return the chosen title."""
        for drawing in self.coordinator.data.drawings:
            if drawing.name == self.coordinator.selected:
                return drawing.title
        return None

    async def async_select_option(self, option: str) -> None:
        """Remember the choice."""
        for drawing in self.coordinator.data.drawings:
            if drawing.title == option:
                self.coordinator.selected = drawing.name
        self.coordinator.async_update_listeners()
