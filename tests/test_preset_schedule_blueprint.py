"""Runs the preset schedule blueprint as a real automation.

The Better Thermostat entity is simulated: a climate state with the
attributes the blueprint reads, and a climate.set_preset_mode action that
changes the preset in that state.
"""

import json
import shutil
from pathlib import Path

import pytest

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

from pytest_homeassistant_custom_component.common import MockConfigEntry

BLUEPRINT = "acul021/better_thermostat_preset_schedule.yaml"
REPO = Path(__file__).parent.parent

CLIMATE = "climate.bt"
SCHEDULE = "schedule.night"
MEMORY = "sensor.test_memory"
AUTOMATION = "automation.night"

TEMPS = {"none": 19.0, "eco": 17.0, "away": 16.0, "sleep": 18.0, "comfort": 21.0}


def _set_climate(hass: HomeAssistant, preset: str, hvac: str = "heat") -> None:
    hass.states.async_set(
        CLIMATE,
        hvac,
        {
            "preset_mode": preset,
            "preset_modes": list(TEMPS),
            "preset_heat_temperatures": json.dumps(TEMPS),
        },
    )


def _preset(hass: HomeAssistant) -> str:
    return hass.states.get(CLIMATE).attributes["preset_mode"]


async def _schedule(hass: HomeAssistant, state: str, preset: str | None = None) -> None:
    hass.states.async_set(SCHEDULE, state, {"preset": preset} if preset else {})
    await hass.async_block_till_done()


def _memory(hass: HomeAssistant) -> dict:
    return hass.states.get(MEMORY).attributes["data"]


@pytest.fixture
async def setup(hass: HomeAssistant, tmp_path: Path, memory_entry: MockConfigEntry):
    """Return a function that creates the automation with the given inputs."""
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints" / "automation" / BLUEPRINT
    target.parent.mkdir(parents=True)
    shutil.copy(REPO / "blueprints" / "automation" / BLUEPRINT, target)

    async def set_preset_mode(call: ServiceCall) -> None:
        for entity_id in call.data["entity_id"]:
            state = hass.states.get(entity_id)
            hass.states.async_set(
                entity_id,
                state.state,
                {**state.attributes, "preset_mode": call.data["preset_mode"]},
            )

    hass.services.async_register("climate", "set_preset_mode", set_preset_mode)
    hass.states.async_set(SCHEDULE, "off", {})

    def config(automation_id: str, thermostats: list[str], **inputs) -> dict:
        return {
            "id": automation_id,
            "alias": automation_id.capitalize(),
            "use_blueprint": {
                "path": BLUEPRINT,
                "input": {
                    "schedule_entity": SCHEDULE,
                    "thermostats": thermostats,
                    **inputs,
                },
            },
        }

    async def create(*extra: dict, **inputs) -> None:
        configs = [config("night", [CLIMATE], **inputs), *extra]
        assert await async_setup_component(hass, "automation", {"automation": configs})
        await hass.async_block_till_done()
        assert hass.states.get(AUTOMATION).state == "on"

    create.config = config
    return create


async def test_restores_previous_preset(hass: HomeAssistant, setup) -> None:
    await setup(memory=MEMORY)
    _set_climate(hass, "eco")

    await _schedule(hass, "on")
    assert _preset(hass) == "sleep"
    assert _memory(hass) == {AUTOMATION: {CLIMATE: "eco"}}

    await _schedule(hass, "off")
    assert _preset(hass) == "eco"
    assert _memory(hass) == {}


async def test_preset_from_schedule_data(hass: HomeAssistant, setup) -> None:
    await setup(memory=MEMORY)
    _set_climate(hass, "none")

    await _schedule(hass, "on", "eco")
    assert _preset(hass) == "eco"

    # Next block starts right away with a different preset.
    await _schedule(hass, "on", "away")
    assert _preset(hass) == "away"

    await _schedule(hass, "off")
    assert _preset(hass) == "none"


async def test_start_with_block_preset_keeps_memory(hass: HomeAssistant, setup) -> None:
    """Turning on with a preset changes state and attribute at once.

    Both the start and the block trigger fire. The block trigger must not
    record the memory again, or the previous preset would be lost.
    """
    await setup(memory=MEMORY)
    _set_climate(hass, "eco")

    await _schedule(hass, "on", "sleep")
    assert _preset(hass) == "sleep"
    assert _memory(hass) == {AUTOMATION: {CLIMATE: "eco"}}

    await _schedule(hass, "off")
    assert _preset(hass) == "eco"


async def test_attribute_only_change_does_nothing(hass: HomeAssistant, setup) -> None:
    """Attribute changes while off (name, next_event) start no run."""
    await setup(memory=MEMORY)
    _set_climate(hass, "eco")

    hass.states.async_set(SCHEDULE, "off", {"next_event": "2026-11-29T22:00:00+01:00"})
    await hass.async_block_till_done()
    assert hass.states.get(AUTOMATION).attributes["last_triggered"] is None
    assert _preset(hass) == "eco"


async def test_manual_change_stays(hass: HomeAssistant, setup) -> None:
    await setup(memory=MEMORY)
    _set_climate(hass, "eco")

    await _schedule(hass, "on")
    assert _preset(hass) == "sleep"

    _set_climate(hass, "comfort")
    await _schedule(hass, "off")
    assert _preset(hass) == "comfort"



async def test_manual_change_becomes_previous_at_block_change(
    hass: HomeAssistant, setup
) -> None:
    """A -> C by hand -> direct switch to block B: B is set, C is remembered."""
    await setup(memory=MEMORY)
    _set_climate(hass, "none")

    await _schedule(hass, "on")
    assert _preset(hass) == "sleep"

    _set_climate(hass, "comfort")
    await _schedule(hass, "on", "eco")
    assert _preset(hass) == "eco"
    assert _memory(hass) == {AUTOMATION: {CLIMATE: "comfort"}}

    await _schedule(hass, "off")
    assert _preset(hass) == "comfort"
    assert _memory(hass) == {}


async def test_manual_change_to_none_at_block_change(hass: HomeAssistant, setup) -> None:
    """A preset set by hand to "none" replaces the remembered preset too."""
    await setup(memory=MEMORY)
    _set_climate(hass, "eco")

    await _schedule(hass, "on")
    assert _memory(hass) == {AUTOMATION: {CLIMATE: "eco"}}

    _set_climate(hass, "none")
    await _schedule(hass, "on", "away")
    assert _preset(hass) == "away"
    assert _memory(hass) == {AUTOMATION: {}}

    await _schedule(hass, "off")
    assert _preset(hass) == "none"


async def test_manual_change_without_memory_at_block_change(
    hass: HomeAssistant, setup
) -> None:
    await setup()
    _set_climate(hass, "none")

    await _schedule(hass, "on")
    _set_climate(hass, "comfort")
    await _schedule(hass, "on", "eco")
    assert _preset(hass) == "eco"

    await _schedule(hass, "off")
    assert _preset(hass) == "none"


async def test_manual_skip_preset_at_block_change(hass: HomeAssistant, setup) -> None:
    """A skip preset set by hand counts as the thermostat's own preset."""
    await setup(memory=MEMORY, skip_presets=["away", "comfort"])
    _set_climate(hass, "none")

    await _schedule(hass, "on")
    assert _preset(hass) == "sleep"

    # comfort (21) is higher than eco (17): eco, and comfort afterwards.
    _set_climate(hass, "comfort")
    await _schedule(hass, "on", "eco")
    assert _preset(hass) == "eco"
    assert _memory(hass) == {AUTOMATION: {CLIMATE: "comfort"}}

    # away (16) is lower than sleep (18): stays on away.
    _set_climate(hass, "away")
    await _schedule(hass, "on", "sleep")
    assert _preset(hass) == "away"
    assert _memory(hass) == {AUTOMATION: {CLIMATE: "away"}}

    await _schedule(hass, "off")
    assert _preset(hass) == "away"


async def test_skip_preset_keeps_lower(hass: HomeAssistant, setup) -> None:
    await setup(memory=MEMORY, skip_presets=["away", "comfort"])

    # away (16) is lower than sleep (18): stays on away.
    _set_climate(hass, "away")
    await _schedule(hass, "on")
    assert _preset(hass) == "away"
    await _schedule(hass, "off")
    assert _preset(hass) == "away"

    # sleep (18) is lower than comfort (21): sleep for the night, then back.
    _set_climate(hass, "comfort")
    await _schedule(hass, "on")
    assert _preset(hass) == "sleep"
    await _schedule(hass, "off")
    assert _preset(hass) == "comfort"


async def test_without_memory(hass: HomeAssistant, setup) -> None:
    await setup(skip_presets=["away"])

    _set_climate(hass, "eco")
    await _schedule(hass, "on")
    assert _preset(hass) == "sleep"
    await _schedule(hass, "off")
    assert _preset(hass) == "none"

    _set_climate(hass, "away")
    await _schedule(hass, "on")
    assert _preset(hass) == "away"
    await _schedule(hass, "off")
    assert _preset(hass) == "away"


async def test_switched_off_thermostat_untouched(hass: HomeAssistant, setup) -> None:
    await setup(memory=MEMORY)
    _set_climate(hass, "eco", hvac="off")

    await _schedule(hass, "on")
    assert _preset(hass) == "eco"
    await _schedule(hass, "off")
    assert _preset(hass) == "eco"


async def test_two_automations_share_one_memory(hass: HomeAssistant, setup) -> None:
    """Both automations start on the same schedule change and use one memory."""
    other = "climate.bt2"
    await setup(setup.config("night2", [other], memory=MEMORY), memory=MEMORY)
    _set_climate(hass, "eco")
    hass.states.async_set(
        other,
        "heat",
        {
            "preset_mode": "comfort",
            "preset_modes": list(TEMPS),
            "preset_heat_temperatures": json.dumps(TEMPS),
        },
    )

    await _schedule(hass, "on")
    assert _preset(hass) == "sleep"
    assert hass.states.get(other).attributes["preset_mode"] == "sleep"
    assert _memory(hass) == {
        AUTOMATION: {CLIMATE: "eco"},
        "automation.night2": {other: "comfort"},
    }

    await _schedule(hass, "off")
    assert _preset(hass) == "eco"
    assert hass.states.get(other).attributes["preset_mode"] == "comfort"
    assert _memory(hass) == {}


async def test_restart_during_night_keeps_memory(hass: HomeAssistant, setup) -> None:
    await setup(memory=MEMORY)
    _set_climate(hass, "eco")
    await _schedule(hass, "on")

    # A restart makes the schedule briefly unavailable. That must not count as
    # a new start that would overwrite the memory.
    await _schedule(hass, "unavailable")
    await _schedule(hass, "on")
    assert _memory(hass) == {AUTOMATION: {CLIMATE: "eco"}}

    await _schedule(hass, "off")
    assert _preset(hass) == "eco"
