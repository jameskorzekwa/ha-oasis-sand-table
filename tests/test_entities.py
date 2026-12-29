"""Entity tests."""

import json
from pathlib import Path

import pytest
from aiohttp import ClientConnectionError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.exceptions import HomeAssistantError

P = "oasis_sand_table"


async def _refresh(hass, entry) -> None:
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def _call(hass, domain, service, entity, **data) -> None:
    await hass.services.async_call(
        domain, service, {"entity_id": f"{domain}.{P}_{entity}", **data}, blocking=True
    )


async def test_setup_moves_nothing(hass, setup, table) -> None:
    """Setup, polling and unload only read."""
    await _refresh(hass, setup)
    assert hass.states.get(f"sensor.{P}_activity").state == "idle"
    assert hass.states.get(f"sensor.{P}_progress").state == STATE_UNKNOWN
    assert await hass.config_entries.async_unload(setup.entry_id)
    assert setup.state is ConfigEntryState.NOT_LOADED
    assert table.commands == []


async def test_not_reachable(hass, table, entry) -> None:
    """Setup is retried while the table is off."""
    table.error = ClientConnectionError()
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize("problem", ["offline", "other_table", "not_json"])
async def test_unavailable(hass, setup, table, problem) -> None:
    """Entities go unavailable when the table does not answer properly."""
    if problem == "offline":
        table.error = TimeoutError()
    elif problem == "other_table":
        table.status["device_id"] = "other"
    else:
        table.status = []
    await _refresh(hass, setup)
    assert hass.states.get(f"sensor.{P}_activity").state == STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("status", "activity"),
    [
        ({"auto": 1}, "waiting"),
        ({"state": "moving", "job": "home"}, "homing"),
        ({"state": "moving", "job": "goto"}, "moving"),
        ({"state": "drawing", "now": "erase out"}, "erasing"),
        ({"state": "drawing", "now": "galaxy"}, "drawing"),
        ({"state": "drawing", "now": "galaxy", "paused": 1}, "paused"),
        ({"state": "stopping"}, "stopping"),
        ({"fault": 2, "homed": 0}, "fault"),
        ({"home_err": 1, "homed": 0}, "fault"),
    ],
)
async def test_activity(hass, setup, table, status, activity) -> None:
    """The activity follows the firmware's fields."""
    table.status.update(status)
    await _refresh(hass, setup)
    assert hass.states.get(f"sensor.{P}_activity").state == activity
    problem = hass.states.get(f"binary_sensor.{P}_problem")
    assert problem.state == ("on" if activity == "fault" else "off")


async def test_drawing_details(hass, setup, table) -> None:
    """Name, progress and time left are shown."""
    table.status.update(state="drawing", now="galaxy", progress=0.425, eta_s=300)
    await _refresh(hass, setup)
    assert hass.states.get(f"sensor.{P}_current_drawing").state == "Galaxy"
    assert float(hass.states.get(f"sensor.{P}_progress").state) == 42.5
    assert float(hass.states.get(f"sensor.{P}_time_remaining").state) == 5
    table.status["now"] = "bloom n=7 d=0.34"
    await _refresh(hass, setup)
    assert hass.states.get(f"sensor.{P}_current_drawing").state == "Bloom"


async def test_choose_then_draw(hass, setup, table) -> None:
    """Choosing sends nothing; Draw starts the choice."""
    draw = f"button.{P}_draw_selected"
    assert hass.states.get(draw).state == STATE_UNAVAILABLE
    await _call(hass, "select", "select_option", "drawing", option="Galaxy")
    assert table.commands == []
    assert hass.states.get(draw).state != STATE_UNAVAILABLE
    await _call(hass, "button", "press", "draw_selected")
    assert table.commands == [("/draw", {"name": "galaxy"})]


async def test_cannot_draw_without_home(hass, setup, table) -> None:
    """Drawing needs a known position; stopping never does."""
    table.status["homed"] = 0
    await _refresh(hass, setup)
    for key in ("draw_random_design", "smooth_sand"):
        assert hass.states.get(f"button.{P}_{key}").state == STATE_UNAVAILABLE
    for key in ("stop", "find_home_position"):
        assert hass.states.get(f"button.{P}_{key}").state != STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("button", "status", "command"),
    [
        ("draw_random_design", {}, ("/gen", {"kind": "random"})),
        ("smooth_sand", {}, ("/smooth", {})),
        ("pause", {"state": "drawing"}, ("/pause", {"on": "1"})),
        ("resume", {"state": "drawing", "paused": 1}, ("/pause", {"on": "0"})),
        ("stop", {"state": "drawing"}, ("/stop", {})),
        ("find_home_position", {}, ("/home", {})),
    ],
)
async def test_buttons(hass, setup, table, button, status, command) -> None:
    """Every button sends its command."""
    table.status.update(status)
    await _refresh(hass, setup)
    await _call(hass, "button", "press", button)
    assert table.commands == [command]


async def test_refused(hass, setup, table) -> None:
    """The table's own reason is shown."""
    table.refuse = "not homed: press Find home first"
    with pytest.raises(HomeAssistantError, match="not homed"):
        await _call(hass, "button", "press", "smooth_sand")
    table.error = ClientConnectionError()
    with pytest.raises(HomeAssistantError):
        await _call(hass, "button", "press", "stop")


@pytest.mark.parametrize(
    ("switch", "path", "param"),
    [
        ("continuous_drawing", "/auto", "on"),
        ("draw_at_power_up", "/auto", "boot"),
        ("erase_before_drawing", "/cfg", "erase_first"),
    ],
)
async def test_switches(hass, setup, table, switch, path, param) -> None:
    """Switches send 1 and 0."""
    await _call(hass, "switch", "turn_on", switch)
    await _call(hass, "switch", "turn_off", switch)
    assert table.commands == [(path, {param: "1"}), (path, {param: "0"})]


async def test_time_between_drawings(hass, setup, table) -> None:
    """Minutes are converted to seconds."""
    entity = f"number.{P}_time_between_drawings"
    assert float(hass.states.get(entity).state) == 10
    await _call(hass, "number", "set_value", "time_between_drawings", value=30)
    assert table.commands == [("/auto", {"hold": "1800"})]


@pytest.mark.parametrize(
    ("data", "command"),
    [
        ({"rgb_color": [0, 0, 255]}, {"c": "0000ff", "mode": "solid"}),
        ({"brightness": 200}, {"b": "200"}),
        ({"effect": "aurora"}, {"mode": "aurora"}),
        (
            {"effect": "comet", "rgb_color": [255, 0, 0]},
            {"mode": "comet", "c": "ff0000"},
        ),
    ],
)
async def test_light(hass, setup, table, data, command) -> None:
    """Color, brightness and effect."""
    state = hass.states.get(f"light.{P}_light")
    assert state.state == "on"
    assert state.attributes["effect"] == "automatic"
    assert state.attributes["rgb_color"] == (255, 176, 96)
    await _call(hass, "light", "turn_on", "light", **data)
    assert table.commands == [("/led", command)]


async def test_light_off_and_back(hass, setup, table) -> None:
    """Turning the light back on restores its last effect."""
    table.status["led_mode"] = 10
    await _refresh(hass, setup)
    await _call(hass, "light", "turn_off", "light")
    table.status["led_mode"] = 0
    await _refresh(hass, setup)
    assert hass.states.get(f"light.{P}_light").state == "off"
    await _call(hass, "light", "turn_on", "light")
    assert table.commands == [("/led", {"mode": "off"}), ("/led", {"mode": "aurora"})]


def test_translations_match() -> None:
    """The shipped English text is the source text."""
    base = Path(__file__).parent.parent / "custom_components" / P
    assert json.loads((base / "strings.json").read_text()) == json.loads(
        (base / "translations" / "en.json").read_text()
    )


PALETTE = "ff2020,ffa000,-104080"


@pytest.mark.parametrize("palette", [None, PALETTE])
async def test_palette_effects_need_support(hass, table, entry, palette) -> None:
    """Multi-color effects appear only when the firmware has a palette."""
    if palette:
        table.status["led_pal"] = palette
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    effects = hass.states.get(f"light.{P}_light").attributes["effect_list"]
    assert ("rainbow" in effects) is bool(palette)
    assert ("colors_blend" in effects) is bool(palette)
    assert bool(hass.states.get(f"light.{P}_effect_color_1")) is bool(palette)
    assert hass.states.get(f"light.{P}_effect_color_4") is None


@pytest.mark.parametrize(
    ("effect", "mode", "number"),
    [
        ("rainbow", "rainbow", 13),
        ("colors_blend", "flow", 14),
        ("colors_bands", "bands", 15),
        ("colors_fade", "fade", 16),
    ],
)
async def test_palette_effect(hass, table, entry, effect, mode, number) -> None:
    """Choosing a multi-color effect sends its mode, and the mode reads back."""
    table.status["led_pal"] = PALETTE
    assert await hass.config_entries.async_setup(entry.entry_id)
    await _call(hass, "light", "turn_on", "light", effect=effect)
    assert table.commands == [("/led", {"mode": mode})]
    table.status["led_mode"] = number
    await _refresh(hass, entry)
    assert hass.states.get(f"light.{P}_light").attributes["effect"] == effect


async def test_effect_colors(hass, table, entry) -> None:
    """Each color can be read, picked, dimmed and left out."""
    table.status["led_pal"] = PALETTE
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    first = hass.states.get(f"light.{P}_effect_color_1")
    assert first.state == "on"
    assert first.attributes["rgb_color"] == (255, 32, 32)
    assert hass.states.get(f"light.{P}_effect_color_3").state == "off"
    await _call(hass, "light", "turn_on", "effect_color_3")
    await _call(hass, "light", "turn_on", "effect_color_1", rgb_color=[0, 255, 0])
    await _call(hass, "light", "turn_on", "effect_color_1", brightness=128)
    await _call(hass, "light", "turn_off", "effect_color_2")
    assert table.commands == [
        ("/led", {"pal3": "on"}),
        ("/led", {"pal1": "00ff00"}),
        ("/led", {"pal1": "801010"}),
        ("/led", {"pal2": "off"}),
    ]
