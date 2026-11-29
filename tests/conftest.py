"""Shared fixtures."""

import pytest

from homeassistant.core import HomeAssistant

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.automation_memory.const import DOMAIN


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture
async def memory_entry(hass: HomeAssistant) -> MockConfigEntry:
    """A loaded memory called "Test Memory" (sensor.test_memory)."""
    entry = MockConfigEntry(domain=DOMAIN, title="Test Memory", data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
