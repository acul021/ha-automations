"""Runs the Danfoss Ally load balancing blueprint as a real automation.

number.set_value is replaced by a mock that records each call. The tests set
the load estimate sensors, fire the 15 minute time pattern and check the
mean every Ally got.
"""

import shutil
from datetime import timedelta
from pathlib import Path

import pytest
from freezegun.api import FrozenDateTimeFactory

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import async_fire_time_changed

BLUEPRINT = "acul021/danfoss_ally_load_balancing.yaml"
REPO = Path(__file__).parent.parent

ESTIMATES = [
    "sensor.ally_1_load_estimate",
    "sensor.ally_2_load_estimate",
    "sensor.ally_3_load_estimate",
]
MEANS = [
    "number.ally_1_load_room_mean",
    "number.ally_2_load_room_mean",
    "number.ally_3_load_room_mean",
]


@pytest.fixture
async def setup(hass: HomeAssistant, tmp_path: Path, freezer: FrozenDateTimeFactory):
    """Return a create function carrying the list of (entity_id, value) writes."""
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints" / "automation" / BLUEPRINT
    target.parent.mkdir(parents=True)
    shutil.copy(REPO / "blueprints" / "automation" / BLUEPRINT, target)
    # A quarter past, so the next time pattern tick is 15 minutes away.
    freezer.move_to(dt_util.utcnow().replace(minute=15, second=0, microsecond=0))

    writes: list[tuple[str, int]] = []
    failing: set[str] = set()

    async def set_value(call: ServiceCall) -> None:
        for entity_id in call.data["entity_id"]:
            if entity_id in failing:
                raise HomeAssistantError(f"{entity_id} did not answer")
            writes.append((entity_id, call.data["value"]))

    hass.services.async_register("number", "set_value", set_value)

    async def create() -> None:
        config = {
            "id": "load",
            "alias": "Load",
            "use_blueprint": {
                "path": BLUEPRINT,
                "input": {"load_estimates": ESTIMATES, "room_means": MEANS},
            },
        }
        assert await async_setup_component(hass, "automation", {"automation": [config]})
        await hass.async_block_till_done()
        assert hass.states.get("automation.load").state == "on"

    async def tick(minutes: int = 15) -> None:
        """Move the clock forward and fire the time pattern."""
        writes.clear()
        freezer.tick(timedelta(minutes=minutes))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()

    create.writes = writes
    create.failing = failing
    create.tick = tick
    yield create

    # Turning the automation off removes the time pattern timer.
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


def _loads(hass: HomeAssistant, *values: str) -> None:
    for entity_id, value in zip(ESTIMATES, values):
        hass.states.async_set(entity_id, value, force_update=True)


async def test_writes_mean_to_all(hass: HomeAssistant, setup) -> None:
    await setup()
    _loads(hass, "1000", "1500", "1100")

    await setup.tick()

    assert setup.writes == [(m, 1200) for m in MEANS]


async def test_leaves_out_invalid_values(hass: HomeAssistant, setup) -> None:
    await setup()
    _loads(hass, "-8000", "1500", "1100")
    await setup.tick()
    assert setup.writes == [(m, 1300) for m in MEANS]

    _loads(hass, "-501", "unavailable", "1100")
    await setup.tick()
    assert setup.writes == [(m, 1100) for m in MEANS]


async def test_keeps_minus_500(hass: HomeAssistant, setup) -> None:
    await setup()
    _loads(hass, "-500", "1500", "1100")

    await setup.tick()

    assert setup.writes == [(m, 700) for m in MEANS]


async def test_leaves_out_values_older_than_90_minutes(
    hass: HomeAssistant, setup
) -> None:
    await setup()
    _loads(hass, "750", "1500", "1100")
    await setup.tick(75)
    assert setup.writes == [(m, 1117) for m in MEANS]

    # Only the second and third Ally report again.
    hass.states.async_set(ESTIMATES[1], "1500", force_update=True)
    hass.states.async_set(ESTIMATES[2], "1100", force_update=True)
    await setup.tick(30)

    assert setup.writes == [(m, 1300) for m in MEANS]


async def test_writes_invalid_without_valid_value(hass: HomeAssistant, setup) -> None:
    await setup()
    _loads(hass, "-8000", "unavailable", "-8000")

    await setup.tick()

    assert setup.writes == [(m, -8000) for m in MEANS]


async def test_continues_after_failing_thermostat(hass: HomeAssistant, setup) -> None:
    await setup()
    setup.failing.add(MEANS[0])
    _loads(hass, "1000", "1500", "1100")

    await setup.tick()

    assert setup.writes == [(m, 1200) for m in MEANS[1:]]
