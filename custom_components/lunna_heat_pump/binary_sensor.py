"""Binary sensor platform for Tuya Heatpump."""
from __future__ import annotations
import logging
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.config_entries import ConfigEntry

from .const import DOMAIN, BINARY_SENSOR_TYPES
from .coordinator import TuyaScaleDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tuya Heatpump binary sensors from a config entry."""
    coordinator: TuyaScaleDataUpdateCoordinator = hass.data[DOMAIN][config_entry.entry_id]
    
    binary_sensors = []
    
    # Online-status binärsensor - LÄGG ALLTID TILL
    binary_sensors.append(TuyaHeatpumpOnlineSensor(coordinator))
    _LOGGER.info("Adding online status binary sensor")
    
    # Lägg till alla definierade binärsensorer
    for binary_sensor_type in BINARY_SENSOR_TYPES:
        binary_sensors.append(TuyaHeatpumpBinarySensor(coordinator, binary_sensor_type))
        if coordinator.data and binary_sensor_type in coordinator.data:
            _LOGGER.info("Adding binary sensor with data: %s", binary_sensor_type)
        else:
            _LOGGER.info("Adding binary sensor without current data: %s", binary_sensor_type)
    
    async_add_entities(binary_sensors)


class TuyaHeatpumpOnlineSensor(BinarySensorEntity):
    """Representation of a Tuya Heatpump Online Status Binary Sensor."""

    def __init__(
        self,
        coordinator: TuyaScaleDataUpdateCoordinator,
    ) -> None:
        """Initialize the online status binary sensor."""
        self.coordinator = coordinator
        
        # Skapa unique_id med enhetsnamn
        device_name_slug = coordinator.device_name.lower().replace(" ", "_").replace("-", "_")
        self._attr_unique_id = f"{device_name_slug}_online_status"
        
        self._attr_name = "Online Status"
        self._attr_device_class = "connectivity"
        self._attr_has_entity_name = True
        
        # Device info
        self._attr_device_info = coordinator.device_info

    @property
    def device_info(self):
        """Return device info."""
        return self.coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        """Return true if the device is online."""
        return self.coordinator.is_online

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        # Online-sensorn ska alltid vara tillgänglig
        return True

    @property
    def icon(self) -> str:
        """Return the icon to use in the frontend."""
        return "mdi:lan-connect" if self.is_on else "mdi:lan-disconnect"

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )


class TuyaHeatpumpBinarySensor(BinarySensorEntity):
    """Representation of a Tuya Heatpump Binary Sensor."""

    def __init__(
        self,
        coordinator: TuyaScaleDataUpdateCoordinator,
        binary_sensor_type: str
    ) -> None:
        """Initialize the binary sensor."""
        self.coordinator = coordinator
        self._binary_sensor_type = binary_sensor_type
        
        # Skapa unique_id med enhetsnamn
        device_name_slug = coordinator.device_name.lower().replace(" ", "_").replace("-", "_")
        self._attr_unique_id = f"{device_name_slug}_{binary_sensor_type}"
        
        # Use translation_key for Home Assistant to handle translations
        self._attr_translation_key = binary_sensor_type
        
        self._attr_device_class = BINARY_SENSOR_TYPES[binary_sensor_type]['device_class']
        self._attr_has_entity_name = True

        # Keep the primary fault visible alongside the always-on online status.
        # DP199 supplies the extended fault bitmap, which is diagnostic data.
        if binary_sensor_type != "fault":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_entity_registry_enabled_default = binary_sensor_type == "extra_fault"
        
        # Enhetsinfo
        self._attr_device_info = coordinator.device_info

    @property
    def device_info(self):
        """Return device info."""
        return self.coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        # Get the actual key to look for in coordinator data
        data_key = BINARY_SENSOR_TYPES[self._binary_sensor_type]['key']
        
        if not self.coordinator.data or data_key not in self.coordinator.data:
            return None
            
        value = self.coordinator.data[data_key]['value']
        
        # Konvertera värde till boolean
        if isinstance(value, bool):
            return value
        elif isinstance(value, (int, float)):
            return bool(value)
        elif isinstance(value, str):
            return value.lower() in ['true', '1', 'on', 'yes', 'enable', 'open']
        
        return False

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        # Allow binary sensors to be available even without current data
        return self.coordinator.last_update_success

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )
