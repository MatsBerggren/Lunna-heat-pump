"""Switch platform for Tuya Heatpump."""
from __future__ import annotations
import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, SWITCH_TYPES
from .coordinator import TuyaScaleDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tuya Heatpump switches from a config entry."""
    coordinator: TuyaScaleDataUpdateCoordinator = hass.data[DOMAIN][config_entry.entry_id]
    
    switches = []
    for switch_type in SWITCH_TYPES:
        # Lägg till alla definierade switches
        switches.append(TuyaHeatpumpSwitch(coordinator, switch_type))
        if coordinator.data and switch_type in coordinator.data:
            _LOGGER.info("Adding switch with data: %s", switch_type)
        else:
            _LOGGER.info("Adding switch without current data: %s", switch_type)
    
    async_add_entities(switches)

class TuyaHeatpumpSwitch(SwitchEntity):
    """Representation of a Tuya Heatpump Switch."""

    def __init__(
        self,
        coordinator: TuyaScaleDataUpdateCoordinator,
        switch_type: str
    ) -> None:
        """Initialize the switch."""
        self.coordinator = coordinator
        self._switch_type = switch_type
        
        # Skapa unique_id med enhetsnamn
        device_name_slug = coordinator.device_name.lower().replace(" ", "_").replace("-", "_")
        self._attr_unique_id = f"{device_name_slug}_{switch_type}"
        
        # Use translation_key for Home Assistant to handle translations
        self._attr_translation_key = switch_type
        
        self._attr_icon = SWITCH_TYPES[switch_type].get('icon')
        self._attr_has_entity_name = True

        # Power is an everyday control. The legacy mute and holiday switches
        # have no verified local datapoints, so register them as opt-in settings.
        if switch_type != "switch":
            self._attr_entity_category = EntityCategory.CONFIG
            self._attr_entity_registry_enabled_default = False
        
        # Enhetsinfo
        self._attr_device_info = coordinator.device_info

    @property
    def device_info(self):
        """Return device info."""
        return self.coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        """Return true if switch is on."""
        # Get the actual key to look for in coordinator data
        data_key = SWITCH_TYPES[self._switch_type]['key']
        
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

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        _LOGGER.info("Turning ON %s", self._switch_type)
        success = await self.coordinator.send_command(self._switch_type, True)
        
        if success:
            _LOGGER.info("✅ Successfully turned ON %s", self._switch_type)
            # Om framgångsrikt, uppdatera state
            await self.coordinator.async_request_refresh()
        else:
            _LOGGER.warning("❌ Failed to turn ON %s", self._switch_type)
            
            # Visa Home Assistant-notis till användaren
            raise HomeAssistantError(
                f"{SWITCH_TYPES[self._switch_type]['name']} kan inte aktiveras. "
                f"Din enhet tillåter inte ändring av denna funktion. "
                f"Vänligen ändra inställningen direkt på enheten."
            )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        _LOGGER.info("Turning OFF %s", self._switch_type)
        success = await self.coordinator.send_command(self._switch_type, False)
        
        if success:
            _LOGGER.info("✅ Successfully turned OFF %s", self._switch_type)
            # Om framgångsrikt, uppdatera state
            await self.coordinator.async_request_refresh()
        else:
            _LOGGER.warning("❌ Failed to turn OFF %s", self._switch_type)
            
            # Visa Home Assistant-notis till användaren
            raise HomeAssistantError(
                f"{SWITCH_TYPES[self._switch_type]['name']} kan inte inaktiveras. "
                f"Din enhet tillåter inte ändring av denna funktion. "
                f"Vänligen ändra inställningen direkt på enheten."
            )

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        # Allow switches to be available even without current data
        return self.coordinator.last_update_success

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )
