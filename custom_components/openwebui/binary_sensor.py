"""Connectivity sensor for Open WebUI."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from . import OpenWebUIConfigEntry
from .api import OpenWebUIError
from .conversation import device_info

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=60)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenWebUIConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    client = entry.runtime_data

    async def _async_update() -> bool:
        try:
            return await client.async_health()
        except OpenWebUIError as err:
            _LOGGER.debug("Open WebUI health check failed: %s", err)
            return False

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name="Open WebUI health",
        update_method=_async_update,
        update_interval=SCAN_INTERVAL,
    )
    await coordinator.async_config_entry_first_refresh()
    async_add_entities([OpenWebUIConnectivitySensor(coordinator, entry)])


class OpenWebUIConnectivitySensor(CoordinatorEntity[DataUpdateCoordinator[bool]], BinarySensorEntity):
    """Shows whether Open WebUI is reachable."""

    _attr_has_entity_name = True
    _attr_translation_key = "connectivity"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator, entry: OpenWebUIConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_connectivity"
        self._attr_device_info = device_info(entry)
        self._attr_extra_state_attributes = {"url": entry.data["url"]}

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data)
