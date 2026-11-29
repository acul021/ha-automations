"""Tests for the Automation Memory integration."""

import pytest

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.automation_memory.const import DOMAIN

ENTITY = "sensor.test_memory"


async def _set(hass: HomeAssistant, key: str, value) -> None:
    await hass.services.async_call(
        DOMAIN, "set", {"entity_id": ENTITY, "key": key, "value": value}, blocking=True
    )


async def _get(hass: HomeAssistant, key: str, **extra) -> dict:
    return await hass.services.async_call(
        DOMAIN,
        "get",
        {"entity_id": ENTITY, "key": key, **extra},
        blocking=True,
        return_response=True,
    )


async def test_config_flow_creates_entry(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Heizung"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Heizung"
    await hass.async_block_till_done()

    state = hass.states.get("sensor.heizung")
    assert state is not None
    assert state.state == "0"
    assert state.attributes["data"] == {}


async def test_set_get_delete(hass: HomeAssistant, memory_entry: MockConfigEntry) -> None:
    await _set(hass, "automation.a", {"climate.x": "eco"})
    await _set(hass, "count", 3)

    state = hass.states.get(ENTITY)
    assert state.state == "2"
    assert state.attributes["data"] == {"automation.a": {"climate.x": "eco"}, "count": 3}

    assert await _get(hass, "automation.a") == {
        "key": "automation.a",
        "value": {"climate.x": "eco"},
        "found": True,
    }
    assert await _get(hass, "missing", default="fallback") == {
        "key": "missing",
        "value": "fallback",
        "found": False,
    }

    await hass.services.async_call(
        DOMAIN, "delete", {"entity_id": ENTITY, "key": "automation.a"}, blocking=True
    )
    state = hass.states.get(ENTITY)
    assert state.state == "1"
    assert state.attributes["data"] == {"count": 3}

    # Deleting a missing key is not an error.
    await hass.services.async_call(
        DOMAIN, "delete", {"entity_id": ENTITY, "key": "automation.a"}, blocking=True
    )


async def test_two_writes_in_a_row_keep_both(
    hass: HomeAssistant, memory_entry: MockConfigEntry
) -> None:
    """Two automations writing at the same moment must not overwrite each other."""
    await hass.services.async_call(
        DOMAIN, "set", {"entity_id": ENTITY, "key": "a", "value": 1}, blocking=False
    )
    await hass.services.async_call(
        DOMAIN, "set", {"entity_id": ENTITY, "key": "b", "value": 2}, blocking=False
    )
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).attributes["data"] == {"a": 1, "b": 2}


async def test_data_survives_reload(
    hass: HomeAssistant, memory_entry: MockConfigEntry
) -> None:
    await _set(hass, "key", "value")

    assert await hass.config_entries.async_reload(memory_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(ENTITY).attributes["data"] == {"key": "value"}
    assert (await _get(hass, "key"))["value"] == "value"


async def test_data_loaded_from_storage(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Test Memory", data={})
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"data": {"stored": True}},
    }
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(ENTITY).attributes["data"] == {"stored": True}


async def test_removing_entry_deletes_storage(
    hass: HomeAssistant, memory_entry: MockConfigEntry, hass_storage: dict
) -> None:
    await _set(hass, "key", "value")
    assert await hass.config_entries.async_unload(memory_entry.entry_id)
    assert f"{DOMAIN}.{memory_entry.entry_id}" in hass_storage

    await hass.config_entries.async_remove(memory_entry.entry_id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}.{memory_entry.entry_id}" not in hass_storage


async def test_rejects_other_entities(
    hass: HomeAssistant, memory_entry: MockConfigEntry
) -> None:
    hass.states.async_set("sensor.other", "1")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "set",
            {"entity_id": "sensor.other", "key": "k", "value": 1},
            blocking=True,
        )
