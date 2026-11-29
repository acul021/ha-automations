"""Sensor that shows the contents of an Automation Memory."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import AutomationMemoryConfigEntry
from .const import ATTR_DATA
from .store import MemoryStore


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AutomationMemoryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([AutomationMemorySensor(entry, entry.runtime_data)])


class AutomationMemorySensor(SensorEntity):
    """State is the number of keys, the "data" attribute holds all of them."""

    _attr_icon = "mdi:database"
    _attr_native_unit_of_measurement = "keys"
    _attr_should_poll = False
    # The data lives in .storage. Keeping it out of the recorder avoids
    # growing the history database with every write.
    _unrecorded_attributes = frozenset({ATTR_DATA})

    def __init__(self, entry: AutomationMemoryConfigEntry, store: MemoryStore) -> None:
        self._store = store
        self._attr_name = entry.title
        self._attr_unique_id = entry.entry_id

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._store.add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> int:
        return len(self._store.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {ATTR_DATA: self._store.data}
