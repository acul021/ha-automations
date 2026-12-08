"""Runs the Danfoss Ally ZHA time sync blueprint as a real automation.

zha.set_zigbee_cluster_attribute is replaced by a mock that records each
call. The thermostats are device registry entries with a ZHA identifier.
"""

import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from freezegun.api import FrozenDateTimeFactory

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

BLUEPRINT = "acul021/danfoss_ally_zha_time_sync.yaml"
REPO = Path(__file__).parent.parent

IEEE_1 = "00:11:22:33:44:55:66:01"
IEEE_2 = "00:11:22:33:44:55:66:02"

ZIGBEE_EPOCH = datetime(2000, 1, 1, tzinfo=dt_util.UTC)


def _zigbee_time(when: datetime) -> int:
    return int((when - ZIGBEE_EPOCH).total_seconds())


# 2026: DST from Sunday 29 March to Sunday 25 October, both at 01:00 UTC.
DST_START_2026 = _zigbee_time(datetime(2026, 3, 29, 1, tzinfo=dt_util.UTC))
DST_END_2026 = _zigbee_time(datetime(2026, 10, 25, 1, tzinfo=dt_util.UTC)) - 1


@pytest.fixture
async def setup(hass: HomeAssistant, tmp_path: Path, freezer: FrozenDateTimeFactory):
    """Return a create function carrying the recorded writes."""
    hass.config.config_dir = str(tmp_path)
    await hass.config.async_set_time_zone("Europe/Berlin")
    target = tmp_path / "blueprints" / "automation" / BLUEPRINT
    target.parent.mkdir(parents=True)
    shutil.copy(REPO / "blueprints" / "automation" / BLUEPRINT, target)

    entry = MockConfigEntry(domain="zha")
    entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    devices = [
        registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={("zha", ieee)}
        ).id
        for ieee in (IEEE_1, IEEE_2)
    ]
    # The software error sensor of each thermostat, on its device.
    entities = er.async_get(hass)
    sensors = [
        entities.async_get_or_create(
            "sensor",
            "zha",
            f"{ieee}-sw_error_code",
            config_entry=entry,
            device_id=device,
            suggested_object_id=f"ally_{n}_software_error",
        ).entity_id
        for n, (ieee, device) in enumerate(zip((IEEE_1, IEEE_2), devices), 1)
    ]
    for sensor in sensors:
        hass.states.async_set(sensor, "nothing", {"invalid_clock_information": False})

    writes: list[tuple[str, int, int]] = []
    failing: set[str] = set()

    async def set_attribute(call: ServiceCall) -> None:
        assert call.data["endpoint_id"] == 1
        assert call.data["cluster_id"] == 10
        assert call.data["cluster_type"] == "in"
        if call.data["ieee"] in failing:
            raise HomeAssistantError(f"{call.data['ieee']} did not answer")
        writes.append(
            (call.data["ieee"], int(call.data["attribute"]), int(call.data["value"]))
        )

    hass.services.async_register("zha", "set_zigbee_cluster_attribute", set_attribute)

    async def create(when: datetime, with_sensors: bool = True) -> None:
        freezer.move_to(when)
        inputs = {"thermostats": devices, "time_of_day": "04:00:00"}
        if with_sensors:
            inputs["error_sensors"] = sensors
        config = {
            "id": "clock",
            "alias": "Clock",
            "use_blueprint": {"path": BLUEPRINT, "input": inputs},
        }
        assert await async_setup_component(hass, "automation", {"automation": [config]})
        await hass.async_block_till_done()

    async def daily_run() -> None:
        """Move to the next 04:00 local time and fire it."""
        local = dt_util.now()
        run = local.replace(hour=4, minute=0, second=0, microsecond=0)
        if run <= local:
            run += timedelta(days=1)
        freezer.move_to(run)
        async_fire_time_changed(hass, run)
        await hass.async_block_till_done()

    create.sensors = sensors
    create.writes = writes
    create.failing = failing
    create.daily_run = daily_run
    yield create

    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


def _by_attribute(writes: list[tuple[str, int, int]], ieee: str) -> dict[int, int]:
    return {attribute: value for i, attribute, value in writes if i == ieee}


async def test_writes_all_attributes_in_winter(hass: HomeAssistant, setup) -> None:
    await setup(datetime(2026, 12, 8, 2, 0, tzinfo=dt_util.UTC))

    await setup.daily_run()

    # 04:00 in Berlin is 03:00 UTC in winter.
    expected_time = _zigbee_time(datetime(2026, 12, 8, 3, 0, tzinfo=dt_util.UTC))
    for ieee in (IEEE_1, IEEE_2):
        assert _by_attribute(setup.writes, ieee) == {
            0: expected_time,
            1: 2,
            2: 3600,
            3: DST_START_2026,
            4: DST_END_2026,
            5: 3600,
        }
    # The time is the last write for each device.
    assert [a for i, a, _ in setup.writes if i == IEEE_1][-1] == 0


async def test_time_zone_is_standard_time_in_summer(
    hass: HomeAssistant, setup
) -> None:
    await setup(datetime(2026, 7, 1, 1, 0, tzinfo=dt_util.UTC))

    await setup.daily_run()

    written = _by_attribute(setup.writes, IEEE_1)
    assert written[2] == 3600
    assert written[0] == _zigbee_time(datetime(2026, 7, 1, 2, 0, tzinfo=dt_util.UTC))


async def test_writes_on_start(hass: HomeAssistant, setup) -> None:
    await setup(datetime(2026, 12, 8, 12, 0, tzinfo=dt_util.UTC))

    # The start trigger listens for the event Home Assistant fires once it
    # has started.
    hass.bus.async_fire("homeassistant_started")
    await hass.async_block_till_done()

    assert len(setup.writes) == 12


async def test_continues_after_failing_thermostat(hass: HomeAssistant, setup) -> None:
    await setup(datetime(2026, 12, 8, 2, 0, tzinfo=dt_util.UTC))
    setup.failing.add(IEEE_1)

    await setup.daily_run()

    assert {i for i, _, _ in setup.writes} == {IEEE_2}
    assert len(setup.writes) == 6


async def test_writes_to_device_whose_clock_is_lost(hass: HomeAssistant, setup) -> None:
    await setup(datetime(2026, 12, 8, 12, 0, tzinfo=dt_util.UTC))

    hass.states.async_set(
        setup.sensors[1], "something", {"invalid_clock_information": True}
    )
    await hass.async_block_till_done()

    assert {i for i, _, _ in setup.writes} == {IEEE_2}
    assert _by_attribute(setup.writes, IEEE_2) == {
        0: _zigbee_time(datetime(2026, 12, 8, 12, 0, tzinfo=dt_util.UTC)),
        1: 2,
        2: 3600,
        3: DST_START_2026,
        4: DST_END_2026,
        5: 3600,
    }


async def test_ignores_other_errors(hass: HomeAssistant, setup) -> None:
    await setup(datetime(2026, 12, 8, 12, 0, tzinfo=dt_util.UTC))

    hass.states.async_set(
        setup.sensors[0],
        "something",
        {"invalid_clock_information": False, "low_battery": True},
    )
    await hass.async_block_till_done()

    assert setup.writes == []


async def test_works_without_error_sensors(hass: HomeAssistant, setup) -> None:
    await setup(datetime(2026, 12, 8, 2, 0, tzinfo=dt_util.UTC), with_sensors=False)
    assert hass.states.get("automation.clock").state == "on"

    await setup.daily_run()

    assert len(setup.writes) == 12
