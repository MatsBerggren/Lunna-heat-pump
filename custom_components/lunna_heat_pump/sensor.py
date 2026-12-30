"""Sensor platform for Tuya Heatpump."""
from __future__ import annotations
import logging
from homeassistant.core import HomeAssistant
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN, SENSOR_TYPES, CONF_INCLUDE_ALL_PROPERTIES, PRIMARY_SENSOR_TYPES,
    DEFAULT_INCLUDE_ALL_PROPERTIES,
)
from .coordinator import TuyaScaleDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


def _raw_property_code(unique_id: str, coordinator: TuyaScaleDataUpdateCoordinator) -> str | None:
    """Recognize legacy raw sensor IDs, never a fixed sensor's ID."""
    prefix = f"{coordinator.device_id}_"
    if not unique_id.startswith(prefix):
        return None
    code = unique_id[len(prefix):]
    # Fixed sensors use a device-name slug rather than the Tuya device ID.
    # Their IDs could overlap if the user names the device after its ID.
    if not code or code in SENSOR_TYPES or code in {"total_energy", "calculated_power"}:
        return None
    return code


def _sync_raw_property_registry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    coordinator: TuyaScaleDataUpdateCoordinator,
    include_all: bool,
) -> set[str]:
    """Hide or restore only raw diagnostics belonging to this config entry.

    Registry entries are deliberately kept so entity IDs and recorder history
    remain intact. Never replace a user's own disabled setting. The operation
    is idempotent on reload, including HA's delayed reload after enabling an
    existing entity.
    """
    registry = er.async_get(hass)
    known_codes = set()
    for entry in er.async_entries_for_config_entry(registry, config_entry.entry_id):
        if (
            entry.platform != DOMAIN
            or not entry.entity_id.startswith("sensor.")
            or entry.entity_category != EntityCategory.DIAGNOSTIC
        ):
            continue
        code = _raw_property_code(entry.unique_id, coordinator)
        if code is None:
            continue
        known_codes.add(code)
        if not include_all and entry.disabled_by is None:
            registry.async_update_entity(
                entry.entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION
            )
        elif include_all and entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
            registry.async_update_entity(entry.entity_id, disabled_by=None)
    return known_codes


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tuya Heatpump sensors from a config entry."""
    coordinator: TuyaScaleDataUpdateCoordinator = hass.data[DOMAIN][config_entry.entry_id]

    include_all = config_entry.options.get(
        CONF_INCLUDE_ALL_PROPERTIES,
        config_entry.data.get(CONF_INCLUDE_ALL_PROPERTIES, DEFAULT_INCLUDE_ALL_PROPERTIES),
    )
    known_raw_codes = _sync_raw_property_registry(
        hass, config_entry, coordinator, include_all
    )
    
    sensors = []
    
    _LOGGER.info("Setting up sensors. Available data keys: %s", list(coordinator.data.keys()) if coordinator.data else "No data yet")
    
    # Log pg60 decoded keys specifically
    if coordinator.data:
        pg60_keys = [k for k in coordinator.data.keys() if k.startswith('pg60_')]
        _LOGGER.info("Available pg60 decoded keys: %s", pg60_keys[:10])  # Show first 10 to avoid spam
    
    # Lägg till normala sensorer - visa alla definierade sensorer även om de inte har data än
    for sensor_type in SENSOR_TYPES:
        if sensor_type == 'total_energy':
            continue  # Lägg till denna separat
        elif sensor_type in ['calculated_power']:
            sensors.append(TuyaHeatpumpSensor(coordinator, sensor_type))
            _LOGGER.info("Adding calculated sensor: %s", sensor_type)
        else:
            # Get the key this sensor will look for
            sensor_key = SENSOR_TYPES[sensor_type]['key']
            # Lägg till alla sensorer, även om de inte har data än
            sensors.append(TuyaHeatpumpSensor(coordinator, sensor_type))
            if coordinator.data and sensor_key in coordinator.data:
                _LOGGER.info("Adding sensor with data: %s (key: %s)", sensor_type, sensor_key)
            else:
                _LOGGER.info("Adding sensor without data: %s (key: %s, key exists: %s)", 
                           sensor_type, sensor_key, sensor_key in coordinator.data if coordinator.data else False)
    
    # Lägg till total energy-sensorn separat
    sensors.append(TuyaEnergySensor(coordinator))

    # Restore raw sensors already registered, even if a particular PG60
    # report has not arrived yet, and include properties received this time.
    if include_all:
        raw_codes = known_raw_codes | set(coordinator.data or {})
        for code in sorted(raw_codes):
            if _raw_property_code(f"{coordinator.device_id}_{code}", coordinator) is None:
                continue
            sensors.append(TuyaExtraPropertySensor(coordinator, code))
            _LOGGER.info("Adding extra property sensor: %s", code)

    
    async_add_entities(sensors)

class TuyaHeatpumpSensor(SensorEntity):
    """Representation of a Tuya Heatpump Sensor."""

    def __init__(
        self,
        coordinator: TuyaScaleDataUpdateCoordinator,
        sensor_type: str
    ) -> None:
        """Initialize the sensor."""
        self.coordinator = coordinator
        self._sensor_type = sensor_type
        
        device_name_slug = coordinator.device_name.lower().replace(" ", "_").replace("-", "_")
        self._attr_unique_id = f"{device_name_slug}_{sensor_type}"
        
        # Use translation_key for Home Assistant to handle translations
        self._attr_translation_key = sensor_type
        
        self._attr_native_unit_of_measurement = SENSOR_TYPES[sensor_type]['unit']
        self._attr_icon = SENSOR_TYPES[sensor_type].get('icon')
        self._attr_device_class = SENSOR_TYPES[sensor_type].get('device_class')
        self._attr_state_class = SENSOR_TYPES[sensor_type].get('state_class')
        self._attr_entity_registry_enabled_default = SENSOR_TYPES[sensor_type].get('enabled_default', True)
        self._attr_entity_category = (
            None if sensor_type in PRIMARY_SENSOR_TYPES else EntityCategory.DIAGNOSTIC
        )
        self._attr_has_entity_name = True
        self._attr_device_info = coordinator.device_info

    @property
    def device_info(self):
        """Return device info."""
        return self.coordinator.device_info

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        if self._sensor_type == "calculated_power":
            value = self._calculate_power()
            _LOGGER.debug("Calculated power sensor: %s = %s", self._sensor_type, value)
            return value
            
        # Get the actual key to look for in coordinator data
        data_key = SENSOR_TYPES[self._sensor_type]['key']
        
        if not self.coordinator.data or data_key not in self.coordinator.data:
            _LOGGER.debug("No data for sensor: %s (key: %s, available keys: %s)", 
                         self._sensor_type, data_key, list(self.coordinator.data.keys()) if self.coordinator.data else "No data")
            return None
            
        value = self.coordinator.data[data_key]['value']
        _LOGGER.debug("Sensor %s (key: %s) raw value: %s", self._sensor_type, data_key, value)
        
        return value

    @property
    def extra_state_attributes(self) -> dict[str, bool | str] | None:
        """Expose the provenance of the last authentic Group1 LAN report."""
        data_key = SENSOR_TYPES[self._sensor_type]['key']
        if not data_key.startswith("pg60_group1_") or not self.coordinator.data:
            return None

        payload = self.coordinator.data.get(data_key, {})
        cached = payload.get("cached")
        received_at = payload.get("received_at")
        # Cloud Group1 payloads and missing data have no local cache metadata.
        if type(cached) is bool and isinstance(received_at, str):
            return {"cached": cached, "received_at": received_at}
        return None

    def _calculate_power(self) -> float | None:
        """Effektberäkning: P = V × I"""
        if not self.coordinator.data:
            return None
            
        voltage = None
        current = None
        
        if 'ac_vol' in self.coordinator.data:
            voltage = self.coordinator.data['ac_vol']['value']
            if isinstance(voltage, (int, float)):
                voltage = voltage
        
        if 'ac_curr' in self.coordinator.data:
            current = self.coordinator.data['ac_curr']['value']
            if isinstance(current, (int, float)):
                current = current
        
        if voltage is not None and current is not None:
            power = voltage * current
            return round(power, 2)
            
        return None

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        if self._sensor_type in ['calculated_power']:
            return self.coordinator.last_update_success
            
        # Allow sensors to be available even if they don't have current data
        # They will show as "Unknown" instead of "Unavailable" 
        return self.coordinator.last_update_success

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )


class TuyaEnergySensor(SensorEntity, RestoreEntity):
    """Total Energy Sensor for Tuya Heatpump."""
    
    _attr_device_class = "energy"
    _attr_native_unit_of_measurement = "Wh"
    _attr_state_class = "total_increasing"
    _attr_icon = "mdi:lightning-bolt"
    _attr_has_entity_name = True
    # The legacy estimate depends on electrical telemetry which is not
    # verified on LAN. Keep its unique ID and allow explicit opt-in.
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: TuyaScaleDataUpdateCoordinator) -> None:
        """Initialize energy sensor."""
        self.coordinator = coordinator
        self._total_energy = 0.0
        self._last_update = None
        self._last_power = 0.0
        
        device_name_slug = coordinator.device_name.lower().replace(" ", "_").replace("-", "_")
        self._attr_unique_id = f"{device_name_slug}_total_energy"
        self._attr_translation_key = "ac_total_energy"
        self._attr_device_info = coordinator.device_info

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        
        # Återställ state
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._total_energy = float(last_state.state)
                _LOGGER.info("Energy sensor state restored: %s Wh", self._total_energy)
            except (ValueError, TypeError):
                self._total_energy = 0.0
        
        # Sätt startvärden
        self._last_power = self._get_current_power() or 0.0
        self._last_update = dt_util.utcnow()
        
        # Lyssna efter uppdateringar
        self.async_on_remove(
            self.coordinator.async_add_listener(self._handle_coordinator_update)
        )

    def _handle_coordinator_update(self) -> None:
        """Handle coordinator update."""
        current_power = self._get_current_power() or 0.0
        current_time = dt_util.utcnow()
        
        # Beräkna energi
        if self._last_update is not None:
            time_diff = (current_time - self._last_update).total_seconds() / 3600.0  # timmar
            
            if time_diff > 0 and self._last_power > 0:
                energy_increment = self._last_power * time_diff  # Wh
                self._total_energy += energy_increment
                _LOGGER.debug("Energy added: %.6f Wh, Total: %.3f Wh", energy_increment, self._total_energy)
        
        # Uppdatera värden
        self._last_power = current_power
        self._last_update = current_time
        
        self.async_write_ha_state()

    def _get_current_power(self) -> float | None:
        """Get current power in watts."""
        if not self.coordinator.data:
            return None
            
        voltage = None
        current = None
        
        if 'ac_vol' in self.coordinator.data:
            voltage = self.coordinator.data['ac_vol']['value']
            if isinstance(voltage, (int, float)) and voltage > 0:
                voltage = float(voltage)
        
        if 'ac_curr' in self.coordinator.data:
            current = self.coordinator.data['ac_curr']['value']
            if isinstance(current, (int, float)) and current > 0:
                current = float(current)
        
        if voltage is not None and current is not None:
            return voltage * current
        
        return None

    @property
    def native_value(self) -> float:
        """Return the total energy in Wh."""
        return round(self._total_energy, 3)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self.coordinator.last_update_success

    @property
    def device_info(self):
        """Return device info."""
        return self.coordinator.device_info



class TuyaExtraPropertySensor(SensorEntity):
    """Generic diagnostic sensor for any Tuya cloud property."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TuyaScaleDataUpdateCoordinator, code: str) -> None:
        self.coordinator = coordinator
        self._code = code
        self._attr_unique_id = f"{coordinator.device_id}_{code}"
        # Use code as translation key for dynamic sensors
        self._attr_translation_key = code
        self._attr_icon = "mdi:database"

    @property
    def device_info(self):
        return self.coordinator.device_info

    @property
    def available(self) -> bool:
        return bool(self.coordinator.data) and self._code in self.coordinator.data

    @property
    def native_value(self):
        item = (self.coordinator.data or {}).get(self._code)
        if not item:
            return None
        value = item.get("value")

        # Home Assistant sensor states must be simple (str/int/float/bool) and not too long.
        # If it's complex or too long, keep it in attributes and present a short marker.
        if isinstance(value, (dict, list)):
            self._attr_extra_state_attributes = {
                "raw_value": value,
                "type": item.get("type"),
                "timestamp": item.get("timestamp"),
                "last_update": item.get("last_update"),
            }
            return "see attributes"

        if isinstance(value, str) and len(value) > 240:
            self._attr_extra_state_attributes = {
                "raw_value": value,
                "type": item.get("type"),
                "timestamp": item.get("timestamp"),
                "last_update": item.get("last_update"),
            }
            return value[:240] + "…"

        self._attr_extra_state_attributes = {
            "type": item.get("type"),
            "timestamp": item.get("timestamp"),
            "last_update": item.get("last_update"),
        }
        return value

    async def async_update(self) -> None:
        # Coordinator handles updates
        return
