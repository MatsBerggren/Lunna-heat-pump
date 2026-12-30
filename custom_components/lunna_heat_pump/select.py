"""Select platform for Tuya Heatpump."""
from __future__ import annotations
import logging
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, SELECT_TYPES
from .coordinator import TuyaScaleDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tuya Heatpump selects from a config entry."""
    coordinator: TuyaScaleDataUpdateCoordinator = hass.data[DOMAIN][config_entry.entry_id]
    
    selects = []
    for select_type in SELECT_TYPES:
        selects.append(TuyaHeatpumpSelect(coordinator, select_type))
        if coordinator.data and select_type in coordinator.data:
            _LOGGER.info("Adding select with data: %s", select_type)
        else:
            _LOGGER.info("Adding select without current data: %s", select_type)
    
    async_add_entities(selects)

class TuyaHeatpumpSelect(SelectEntity):
    """Representation of a Tuya Heatpump Select."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TuyaScaleDataUpdateCoordinator,
        select_type: str
    ) -> None:
        """Initialize the select."""
        self.coordinator = coordinator
        self._select_type = select_type
        
        # Skapa unique_id med enhetsnamn
        device_name_slug = coordinator.device_name.lower().replace(" ", "_").replace("-", "_")
        self._attr_unique_id = f"{device_name_slug}_{select_type}"
        
        # Retain the existing work-mode key, and give the sampling frequency
        # its own label instead of displaying it as another work-mode select.
        self._attr_translation_key = (
            "work_mode" if select_type == "mode" else "sample_frequency"
        )
        self._attr_icon = SELECT_TYPES[select_type].get('icon')
        
        # Set options from SELECT_TYPES definition
        self._attr_options = SELECT_TYPES[select_type]['options']

        # Sampling frequency is a configuration setting, not a daily control.
        if select_type == "sample_fre_set":
            self._attr_entity_category = EntityCategory.CONFIG
        
        # Enhetsinfo
        self._attr_device_info = coordinator.device_info

    @property
    def device_info(self):
        """Return device info."""
        return self.coordinator.device_info

    @property
    def current_option(self) -> str | None:
        """Return the current selected option."""
        # Get the actual key to look for in coordinator data
        data_key = SELECT_TYPES[self._select_type]['key']
        
        if not self.coordinator.data or data_key not in self.coordinator.data:
            return None
            
        value = self.coordinator.data[data_key]['value']
        if isinstance(value, str):
            return value
        
        _LOGGER.warning("Unexpected value type for %s: %s", self._select_type, type(value))
        return None

    async def async_select_option(self, option: str) -> None:
        """Change the selected option."""
        _LOGGER.info("Changing %s to %s", self._select_type, option)
        
        success = await self.coordinator.send_command(self._select_type, option)
        
        if success:
            _LOGGER.info("✅ Successfully changed %s to %s", self._select_type, option)
            # Om framgångsrikt, uppdatera state
            await self.coordinator.async_request_refresh()
        else:
            _LOGGER.warning("❌ Failed to change %s to %s", self._select_type, option)
            
            # Report the actual setting without assuming why the write failed.
            setting = "Driftläget" if self._select_type == "mode" else "Samplingsfrekvensen"
            raise HomeAssistantError(
                f"{setting} kunde inte ändras via Home Assistant. "
                "Kontrollera inställningen direkt på värmepumpen."
            )

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        # Allow selects to be available even without current data
        return self.coordinator.last_update_success

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )
