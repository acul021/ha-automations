"""Automation Memory: key-value storage that automations can write and read."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_DEFAULT,
    ATTR_KEY,
    ATTR_VALUE,
    DOMAIN,
    SERVICE_DELETE,
    SERVICE_GET,
    SERVICE_SET,
)
from .store import MemoryStore

PLATFORMS = [Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type AutomationMemoryConfigEntry = ConfigEntry[MemoryStore]

_BASE_SCHEMA = {
    vol.Required(ATTR_ENTITY_ID): cv.entity_id,
    vol.Required(ATTR_KEY): cv.string,
}
SET_SCHEMA = vol.Schema({**_BASE_SCHEMA, vol.Required(ATTR_VALUE): object})
GET_SCHEMA = vol.Schema({**_BASE_SCHEMA, vol.Optional(ATTR_DEFAULT): object})
DELETE_SCHEMA = vol.Schema(_BASE_SCHEMA)


def _get_store(hass: HomeAssistant, entity_id: str) -> MemoryStore:
    """Return the store behind a memory sensor entity."""
    entity = er.async_get(hass).async_get(entity_id)
    if entity is None or entity.platform != DOMAIN or entity.config_entry_id is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_a_memory",
            translation_placeholders={"entity_id": entity_id},
        )
    entry: AutomationMemoryConfigEntry | None = hass.config_entries.async_get_entry(
        entity.config_entry_id
    )
    if entry is None or entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_loaded",
            translation_placeholders={"entity_id": entity_id},
        )
    return entry.runtime_data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions. They work on any memory entry."""

    async def handle_set(call: ServiceCall) -> None:
        store = _get_store(hass, call.data[ATTR_ENTITY_ID])
        store.set(call.data[ATTR_KEY], call.data[ATTR_VALUE])

    async def handle_get(call: ServiceCall) -> ServiceResponse:
        store = _get_store(hass, call.data[ATTR_ENTITY_ID])
        key = call.data[ATTR_KEY]
        found = key in store.data
        value: Any = store.data[key] if found else call.data.get(ATTR_DEFAULT)
        return {ATTR_KEY: key, ATTR_VALUE: value, "found": found}

    async def handle_delete(call: ServiceCall) -> None:
        store = _get_store(hass, call.data[ATTR_ENTITY_ID])
        store.delete(call.data[ATTR_KEY])

    hass.services.async_register(DOMAIN, SERVICE_SET, handle_set, SET_SCHEMA)
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET,
        handle_get,
        GET_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(DOMAIN, SERVICE_DELETE, handle_delete, DELETE_SCHEMA)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: AutomationMemoryConfigEntry
) -> bool:
    store = MemoryStore(hass, entry.entry_id)
    await store.async_load()
    entry.runtime_data = store
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: AutomationMemoryConfigEntry
) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_flush()
    return unloaded


async def async_remove_entry(
    hass: HomeAssistant, entry: AutomationMemoryConfigEntry
) -> None:
    """Delete the stored data when the memory is deleted."""
    await MemoryStore(hass, entry.entry_id).async_remove()
