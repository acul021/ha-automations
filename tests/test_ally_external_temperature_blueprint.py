"""Runs the Danfoss Ally external temperature blueprint as a real automation.

number.set_value is replaced by a mock that records each call, so the tests
see which thermostat got which value.
"""

import shutil
from datetime import timedelta
from pathlib import Path

import pytest

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import async_fire_time_changed

BLUEPRINT = "acul021/danfoss_ally_external_temperature.yaml"
REPO = Path(__file__).parent.parent

SENSOR = "sensor.room_temperature"
ALLY_1 = "number.ally_1_external_measured_room_sensor"
ALLY_2 = "number.ally_2_external_measured_room_sensor"


@pytest.fixture
async def setup(hass: HomeAssistant, tmp_path: Path):
    """Return the list of (entity_id, value) writes and a create function."""
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints" / "automation" / BLUEPRINT
    target.parent.mkdir(parents=True)
    shutil.copy(REPO / "blueprints" / "automation" / BLUEPRINT, target)

    writes: list[tuple[str, float]] = []
    failing: set[str] = set()

    async def set_value(call: ServiceCall) -> None:
        for entity_id in call.data["entity_id"]:
            if entity_id in failing:
                raise HomeAssistantError(f"{entity_id} did not answer")
            writes.append((entity_id, float(call.data["value"])))

    hass.services.async_register("number", "set_value", set_value)
    hass.states.async_set(SENSOR, "21.0")

    async def create(**inputs) -> None:
        config = {
            "id": "ally",
            "alias": "Ally",
            "use_blueprint": {
                "path": BLUEPRINT,
                "input": {
                    "temperature_sensor": SENSOR,
                    "thermostats": [ALLY_1, ALLY_2],
                    **inputs,
                },
            },
        }
        assert await async_setup_component(hass, "automation", {"automation": [config]})
        await hass.async_block_till_done()
        assert hass.states.get("automation.ally").state == "on"

    create.writes = writes
    create.failing = failing
    yield create

    # Turning the automation off removes the time pattern timer.
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_writes_new_value_to_all_thermostats(hass: HomeAssistant, setup) -> None:
    await setup()

    hass.states.async_set(SENSOR, "21.46")
    await hass.async_block_till_done()

    assert setup.writes == [(ALLY_1, 21.5), (ALLY_2, 21.5)]


async def test_ignores_attribute_change(hass: HomeAssistant, setup) -> None:
    await setup()

    hass.states.async_set(SENSOR, "21.0", {"battery": 80})
    await hass.async_block_till_done()

    assert setup.writes == []


async def test_writes_at_interval(hass: HomeAssistant, setup) -> None:
    await setup(interval="/10")

    now = dt_util.utcnow()
    next_tick = now.replace(second=0, microsecond=0) + timedelta(
        minutes=10 - now.minute % 10
    )
    async_fire_time_changed(hass, next_tick)
    await hass.async_block_till_done()

    assert setup.writes == [(ALLY_1, 21.0), (ALLY_2, 21.0)]


async def test_skips_unavailable_sensor(hass: HomeAssistant, setup) -> None:
    await setup()

    hass.states.async_set(SENSOR, "unavailable")
    await hass.async_block_till_done()

    assert setup.writes == []


async def test_continues_after_failing_thermostat(hass: HomeAssistant, setup) -> None:
    await setup()
    setup.failing.add(ALLY_1)

    hass.states.async_set(SENSOR, "22.0")
    await hass.async_block_till_done()

    assert setup.writes == [(ALLY_2, 22.0)]
