"""Buttons."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OasisConfigEntry, OasisCoordinator
from .entity import OasisEntity

PARALLEL_UPDATES = 1


def _names(coordinator: OasisCoordinator) -> set[str]:
    return {drawing.name for drawing in coordinator.data.drawings}


@dataclass(frozen=True, kw_only=True)
class OasisButtonDescription(ButtonEntityDescription):
    """Describes a button."""

    path: str
    params: dict[str, str | int] = field(default_factory=dict)
    usable: Callable[[OasisCoordinator], bool] = lambda coordinator: True


BUTTONS = (
    OasisButtonDescription(
        key="draw",
        path="/draw",
        usable=lambda c: c.data.ready and c.selected in _names(c),
    ),
    OasisButtonDescription(
        key="draw_random",
        path="/gen",
        params={"kind": "random"},
        usable=lambda c: c.data.ready and not c.data.busy,
    ),
    OasisButtonDescription(
        key="smooth_sand", path="/smooth", usable=lambda c: c.data.ready
    ),
    OasisButtonDescription(
        key="pause",
        path="/pause",
        params={"on": 1},
        usable=lambda c: c.data.busy and not c.data.paused,
    ),
    OasisButtonDescription(
        key="resume",
        path="/pause",
        params={"on": 0},
        usable=lambda c: c.data.paused,
    ),
    # Always usable: never hide the way to stop the motors.
    OasisButtonDescription(key="stop", path="/stop"),
    OasisButtonDescription(
        key="find_home",
        path="/home",
        entity_category=EntityCategory.CONFIG,
        usable=lambda c: not c.data.busy,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons."""
    async_add_entities(OasisButton(entry.runtime_data, desc) for desc in BUTTONS)


class OasisButton(OasisEntity, ButtonEntity):
    """A button."""

    entity_description: OasisButtonDescription

    def __init__(
        self, coordinator: OasisCoordinator, description: OasisButtonDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        """Return True when pressing it makes sense."""
        return super().available and self.entity_description.usable(self.coordinator)

    async def async_press(self) -> None:
        """Send the command."""
        params = dict(self.entity_description.params)
        if self.entity_description.key == "draw":
            params["name"] = str(self.coordinator.selected)
        await self.coordinator.async_command(self.entity_description.path, **params)
