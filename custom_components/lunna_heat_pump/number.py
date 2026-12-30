"""Number platform for Tuya Heatpump."""
from __future__ import annotations
import logging
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, NUMBER_TYPES
from .coordinator import TuyaScaleDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tuya Heatpump numbers from a config entry."""
    coordinator: TuyaScaleDataUpdateCoordinator = hass.data[DOMAIN][config_entry.entry_id]
    
    numbers = []
    for number_type in NUMBER_TYPES:
        numbers.append(TuyaHeatpumpNumber(coordinator, number_type))
        if coordinator.data and number_type in coordinator.data:
            _LOGGER.info("Adding number with data: %s", number_type)
        else:
            _LOGGER.info("Adding number without current data: %s", number_type)
    
    async_add_entities(numbers)

class TuyaHeatpumpNumber(NumberEntity):
    """Representation of a Tuya Heatpump Number."""

    def __init__(
        self,
        coordinator: TuyaScaleDataUpdateCoordinator,
        number_type: str
    ) -> None:
        """Initialize the number."""
        self.coordinator = coordinator
        self._number_type = number_type
        
        # Skapa unique_id med enhetsnamn
        device_name_slug = coordinator.device_name.lower().replace(" ", "_").replace("-", "_")
        self._attr_unique_id = f"{device_name_slug}_{number_type}"
        
        # Use translation_key for Home Assistant to handle translations
        self._attr_translation_key = number_type
        
        self._attr_icon = NUMBER_TYPES[number_type].get('icon')
        self._attr_native_unit_of_measurement = NUMBER_TYPES[number_type]['unit']
        self._attr_native_min_value = NUMBER_TYPES[number_type]['min']
        self._attr_native_max_value = NUMBER_TYPES[number_type]['max']
        self._attr_native_step = NUMBER_TYPES[number_type]['step']
        self._attr_has_entity_name = True
        self._attr_mode = NumberMode.BOX  # Box-läge istället för slider

        # Setpoint bounds are configuration, unlike the everyday setpoint.
        if number_type != "heat_settemp":
            self._attr_entity_category = EntityCategory.CONFIG
        
        # Enhetsinfo
        self._attr_device_info = coordinator.device_info

    @property
    def device_info(self):
        """Return device info."""
        return self.coordinator.device_info

    @property
    def native_value(self) -> float | None:
        """Return the current value."""
        # Get the actual key to look for in coordinator data
        data_key = NUMBER_TYPES[self._number_type]['key']
        
        if not self.coordinator.data or data_key not in self.coordinator.data:
            return None
            
        value = self.coordinator.data[data_key]['value']
        
        # For pg60 decoded data, use value directly. For original API data, convert if needed
        if data_key.startswith('pg60_'):
            return float(value) if isinstance(value, (int, float)) else None
        
        # heat_settemp, heat_settempup, heat_settemplow come as correct values from API (no scaling needed)
        if data_key in ['heat_settemp', 'heat_settempup', 'heat_settemplow']:
            return float(value) if isinstance(value, (int, float)) else None
        
        # Other values might need scaling (divide by 10)
        if isinstance(value, (int, float)):
            return value / 10.0
        
        _LOGGER.warning("Unexpected value type for %s: %s", self._number_type, type(value))
        return None

    async def async_set_native_value(self, value: float) -> None:
        """Set new value - try to write, show error if fails."""
        # Get the data key for this number type
        data_key = NUMBER_TYPES[self._number_type]['key']
        
        # heat_settemp, heat_settempup, heat_settemplow use values directly (no scaling)
        if data_key in ['heat_settemp', 'heat_settempup', 'heat_settemplow']:
            api_value = int(value)
        else:
            # Other values need to be scaled up (multiply by 10)  
            api_value = int(value * 10)
        
        _LOGGER.info("Attempting to set %s to %s°C (API value: %s)", 
                    self._number_type, value, api_value)
        
        success = await self.coordinator.send_command(self._number_type, api_value)
        
        if success:
            _LOGGER.info("✅ Successfully set %s to %s°C", self._number_type, value)
            # Om framgångsrikt, uppdatera state
            await self.coordinator.async_request_refresh()
        else:
            _LOGGER.warning("❌ Failed to set %s to %s°C", self._number_type, value)
            
            # Visa svenskt felmeddelande baserat på inställningstyp
            setting_name = NUMBER_TYPES[self._number_type]['name']
            
            if self._number_type == 'heat_settemplow':
                error_msg = (
                    f"Min temperatur kan inte ändras via Home Assistant. "
                    f"Din värmepump tillåter inte fjärrstyrning av denna inställning. "
                    f"Ändra inställningen direkt på värmepumpen."
                )
            elif self._number_type == 'heat_settempup': 
                error_msg = (
                    f"Max temperatur kan inte ändras via Home Assistant. "
                    f"Din värmepump tillåter inte fjärrstyrning av denna inställning. "
                    f"Ändra inställningen direkt på värmepumpen."
                )
            else:
                error_msg = (
                    f"{setting_name} kunde inte ändras. "
                    f"Värmepumpen tillåter inte att denna inställning ändras via fjärrstyrning. "
                    f"Prova att ändra inställningen direkt på enheten."
                )
            
            raise HomeAssistantError(error_msg)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        # Allow numbers to be available even without current data
        return self.coordinator.last_update_success

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )
