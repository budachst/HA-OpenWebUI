"""
Sensor platform for OpenWebUI integration.
"""

import logging
import asyncio
import aiohttp
from datetime import timedelta

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_PROTOCOL, CONF_API_KEY
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from . import DOMAIN

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=30)

async def async_setup_entry(hass, entry, async_add_entities):
    """Set up OpenWebUI sensors from a config entry."""
    coordinator = OpenWebUISensorCoordinator(hass, entry)
    await coordinator.async_refresh()
    
    async_add_entities([
        OpenWebUISensor(coordinator)
    ], True)

class OpenWebUISensorCoordinator(DataUpdateCoordinator):
    """Data update coordinator for OpenWebUI sensor."""
    
    def __init__(self, hass, entry):
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="OpenWebUI",
            update_interval=SCAN_INTERVAL
        )
        self.host = entry.data.get(CONF_HOST)
        self.port = entry.data.get(CONF_PORT)
        self.protocol = entry.data.get(CONF_PROTOCOL, "http")
        self.api_key = entry.data.get(CONF_API_KEY)
        
    async def _async_update_data(self):
        """Fetch data from OpenWebUI."""
        try:
            url = f"{self.protocol}://{self.host}:{self.port}/api/health"
            
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        return {"status": "online", "message": "Connected to OpenWebUI"}
                    else:
                        return {"status": "offline", "message": f"HTTP Error: {response.status}"}
                        
        except asyncio.TimeoutError:
            return {"status": "offline", "message": "Connection timeout"}
        except aiohttp.ClientError as err:
            return {"status": "offline", "message": f"Client error: {err}"}
        except Exception as err:
            return {"status": "offline", "message": f"Unexpected error: {err}"}

class OpenWebUISensor(CoordinatorEntity):
    """Representation of an OpenWebUI sensor."""
    
    def __init__(self, coordinator):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_name = "OpenWebUI Status"
        self._attr_unique_id = "openwebui_status"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, "openwebui")},
            "name": "OpenWebUI",
            "model": "OpenWebUI Integration",
            "entry_type": DeviceEntryType.SERVICE,
        }
    
    @property
    def state(self):
        """Return the state of the sensor."""
        if self.coordinator.data:
            return self.coordinator.data.get("status", "unknown")
        return "unknown"
    
    @property
    def extra_state_attributes(self):
        """Return the attributes of the sensor."""
        if self.coordinator.data:
            return {
                "message": self.coordinator.data.get("message", ""),
                "host": self.coordinator.host,
                "port": self.coordinator.port,
                "protocol": self.coordinator.protocol
            }
        return {}