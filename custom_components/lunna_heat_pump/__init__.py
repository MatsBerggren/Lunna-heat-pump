"""The Lunna Heat Pump integration."""
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PLATFORMS, VERSION
from .coordinator import TuyaScaleDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

# Test logging to verify module loads
_LOGGER.warning("🔥 LUNNA HEAT PUMP v%s MODULE LOADED - This should appear in logs!", VERSION)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Lunna Heat Pump from a config entry."""
    _LOGGER.info("🚀 Starting Lunna Heat Pump v%s integration setup...", VERSION)
    _LOGGER.info("Entry ID: %s", entry.entry_id)
    
    coordinator = TuyaScaleDataUpdateCoordinator(hass, entry)
    _LOGGER.info("📡 Created coordinator")
    
    # Hämta enhetsinfo först
    try:
        await coordinator.get_device_info()
        _LOGGER.info("✅ Device info retrieved successfully")
    except Exception as e:
        await coordinator.async_close()
        _LOGGER.error("❌ Failed to get device info: %s", e)
        return False
    
    try:
        await coordinator.async_config_entry_first_refresh()
        _LOGGER.info("✅ First refresh completed successfully")
        _LOGGER.info("Data keys available: %s", list(coordinator.data.keys()) if coordinator.data else "No data")
    except Exception as e:
        await coordinator.async_close()
        _LOGGER.error("❌ First refresh failed: %s", e)
        return False
    
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    _LOGGER.info("📝 Coordinator stored in hass.data")
    
    # Setup all platforms
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await coordinator.async_close()
        hass.data[DOMAIN].pop(entry.entry_id, None)
        raise
    coordinator.async_start_local_listener()
    _LOGGER.info("🔧 All platforms setup completed")
    
    entry.async_on_unload(entry.add_update_listener(async_update_options))
    
    _LOGGER.info("🎉 Lunna Heat Pump integration setup completed successfully!")
    return True

async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Update options."""
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_close()

    return unload_ok
