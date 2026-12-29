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
from homeassistant.const import EntityCategory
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
# Only on firmware that reports a palette ("led_pal").
PALETTE_EFFECTS: dict[str, tuple[int, str]] = {
    "rainbow": (13, "rainbow"),
    "colors_blend": (14, "flow"),
    "colors_bands": (15, "bands"),
    "colors_fade": (16, "fade"),
}
ALL_EFFECTS = EFFECTS | PALETTE_EFFECTS
EFFECT_BY_MODE = {number: effect for effect, (number, _) in ALL_EFFECTS.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OasisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the light, and the colors its multi-color effects use."""
    coordinator = entry.runtime_data
    entities: list[LightEntity] = [OasisLight(coordinator)]
    if palette := coordinator.data.status.get("led_pal"):
        entities.extend(
            OasisEffectColor(coordinator, slot)
            for slot in range(len(palette.split(",")))
        )
    async_add_entities(entities)


class OasisLight(OasisEntity, LightEntity):
    """The light ring."""

    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_supported_features = LightEntityFeature.EFFECT

    def __init__(self, coordinator: OasisCoordinator) -> None:
        """Initialize."""
        super().__init__(coordinator, "light")
        self._last_effect = self.effect or "automatic"
        self._attr_effect_list = list(
            ALL_EFFECTS if coordinator.data.status.get("led_pal") else EFFECTS
        )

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
        if effect in ALL_EFFECTS:
            params["mode"] = ALL_EFFECTS[effect][1]
        if ATTR_BRIGHTNESS in kwargs:
            params["b"] = kwargs[ATTR_BRIGHTNESS]
        elif not self.brightness:
            params["b"] = DEFAULT_BRIGHTNESS
        if params:
            await self.coordinator.async_command("/led", **params)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self.coordinator.async_command("/led", mode="off")


class OasisEffectColor(OasisEntity, LightEntity):
    """One of the colors the multi-color effects use; on means in use."""

    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    # Keeps these out of "turn off the lights in this room".
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: OasisCoordinator, slot: int) -> None:
        """Initialize."""
        super().__init__(coordinator, "effect_color")
        self._slot = slot
        self._attr_unique_id = f"{self._attr_unique_id}_{slot + 1}"
        self._attr_translation_placeholders = {"number": str(slot + 1)}

    @property
    def _value(self) -> str:
        """Return the color as the table has it; a minus means not in use."""
        colors = self.coordinator.data.status.get("led_pal", "").split(",")
        return colors[self._slot] if self._slot < len(colors) else ""

    @property
    def available(self) -> bool:
        """Return False if the table no longer has this color."""
        return super().available and bool(self._value)

    @property
    def is_on(self) -> bool:
        """Return True when the effects use this color."""
        return not self._value.startswith("-")

    @property
    def _stored(self) -> tuple[int, int, int]:
        value = int(self._value.lstrip("-") or "0", 16)
        return (value >> 16 & 255, value >> 8 & 255, value & 255)

    @property
    def brightness(self) -> int:
        """Return the brightness, which the table keeps as part of the color."""
        return max(self._stored)

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        """Return the color at full brightness."""
        red, green, blue = self._stored
        if not (top := max(red, green, blue)):
            return (255, 255, 255)
        return (
            round(red * 255 / top),
            round(green * 255 / top),
            round(blue * 255 / top),
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Use this color, or change it."""
        value = "on"
        if ATTR_RGB_COLOR in kwargs or ATTR_BRIGHTNESS in kwargs:
            level = kwargs.get(ATTR_BRIGHTNESS, self.brightness or 255)
            color = kwargs.get(ATTR_RGB_COLOR, self.rgb_color)
            value = "".join(f"{round(part * level / 255):02x}" for part in color)
        await self.coordinator.async_command("/led", **{f"pal{self._slot + 1}": value})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Leave this color out."""
        await self.coordinator.async_command("/led", **{f"pal{self._slot + 1}": "off"})
