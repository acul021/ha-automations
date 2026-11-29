"""Persistent key-value store behind one Automation Memory entry."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION

SAVE_DELAY = 1


class MemoryStore:
    """Holds the keys and values of one memory and saves them to .storage."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}"
        )
        self.data: dict[str, Any] = {}
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        stored = await self._store.async_load()
        self.data = dict(stored.get("data", {})) if stored else {}

    @callback
    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
        self._changed()

    @callback
    def delete(self, key: str) -> bool:
        if key not in self.data:
            return False
        del self.data[key]
        self._changed()
        return True

    @callback
    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    async def async_flush(self) -> None:
        """Write pending changes now instead of after the save delay."""
        await self._store.async_save({"data": self.data})

    async def async_remove(self) -> None:
        await self._store.async_remove()

    @callback
    def _changed(self) -> None:
        self._store.async_delay_save(lambda: {"data": self.data}, SAVE_DELAY)
        for listener in list(self._listeners):
            listener()
