"""The light ring."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    EFFECT_OFF,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OasisConfigEntry, OasisCoordinator
from .entity import OasisEntity

PARALLEL_UPDATES = 1
MODE_OFF = 0
DEFAULT_BRIGHTNESS = 140
# effect -> (number in the status, name in the command)
EFFECTS: dict[str, tuple[int, str]] = {
    EFFECT_OFF: (1, "solid"),
    "automatic": (9, "auto"),
    "show": (8, "show"),
    "follow_ball": (6, "follow"),
    "progress": (4, "progress"),
    "comet": (2, "comet"),
    "arc": (7, "arc"),
    "aurora": (10, "aurora"),
    "fireflies": (12, "fireflies"),
    "breathe": (3, "breathe"),
    "breathing_exercise": (11, "breath"),
}
EFFECT_BY_MODE = {number: effect for effect, (number, _) in EFFECTS.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the light."""
    async_add_entities([OasisLight(entry.runtime_data)])


class OasisLight(OasisEntity, LightEntity):
    """The light ring."""

    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = list(EFFECTS)

    def __init__(self, coordinator: OasisCoordinator) -> None:
        """Initialize."""
        super().__init__(coordinator, "light")
        self._last_effect = self.effect or "automatic"

    def _handle_coordinator_update(self) -> None:
        if effect := self.effect:
            self._last_effect = effect
        super()._handle_coordinator_update()

    @property
    def is_on(self) -> bool:
        """Return True when lit."""
        status = self.coordinator.data.status
        return status["led_mode"] != MODE_OFF and status.get("led_b", 255) > 0

    @property
    def brightness(self) -> int:
        """Return the brightness."""
        return self.coordinator.data.status.get("led_b", 0)

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        """Return the color."""
        value = int(self.coordinator.data.status.get("led_c", "ffffff"), 16)
        return (value >> 16 & 255, value >> 8 & 255, value & 255)

    @property
    def effect(self) -> str | None:
        """Return the effect."""
        return EFFECT_BY_MODE.get(self.coordinator.data.status["led_mode"])

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on, or change the light."""
        params: dict[str, str | int] = {}
        effect = kwargs.get(ATTR_EFFECT)
        if ATTR_RGB_COLOR in kwargs:
            params["c"] = "{:02x}{:02x}{:02x}".format(*kwargs[ATTR_RGB_COLOR])
            effect = effect or EFFECT_OFF  # a plain color means a plain light
        if effect is None and self.coordinator.data.status["led_mode"] == MODE_OFF:
            effect = self._last_effect
        if effect in EFFECTS:
            params["mode"] = EFFECTS[effect][1]
        if ATTR_BRIGHTNESS in kwargs:
            params["b"] = kwargs[ATTR_BRIGHTNESS]
        elif not self.brightness:
            params["b"] = DEFAULT_BRIGHTNESS
        if params:
            await self.coordinator.async_command("/led", **params)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self.coordinator.async_command("/led", mode="off")
