"""Constants for the Lunna Heat Pump integration."""
from __future__ import annotations
from typing import Any, Dict, List, TYPE_CHECKING

if TYPE_CHECKING:
    # Bara för type checking - importeras inte vid runtime
    try:
        from homeassistant.const import Platform as HAPlatform
        from homeassistant.const import UnitOfPressure as HAUnitOfPressure
        Platform = HAPlatform
        UnitOfPressure = HAUnitOfPressure
    except ImportError:
        pass

# Runtime imports med fallback
try:
    from homeassistant.const import Platform, UnitOfPressure
    _ha_available = True
except ImportError:
    _ha_available = False
    
    # Mock classes för utvecklingsmiljön
    class Platform:
        """Platform constants matching Home Assistant values."""
        SENSOR: str = "sensor"
        BINARY_SENSOR: str = "binary_sensor"
        SWITCH: str = "switch"
        NUMBER: str = "number"
        SELECT: str = "select"
    
    class UnitOfPressure:
        """Pressure unit constants matching Home Assistant values."""
        BAR: str = "bar"

DOMAIN = "lunna_heat_pump"
VERSION = "2.6.0"

PLATFORMS: List[str] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.SELECT
]

DEFAULT_SCAN_INTERVAL = 3
CONF_SCAN_INTERVAL = "scan_interval"
CONF_INCLUDE_ALL_PROPERTIES = "include_all_properties"
DEFAULT_INCLUDE_ALL_PROPERTIES = False

# Configuration
CONF_ACCESS_ID = "access_id"
CONF_ACCESS_KEY = "access_key"
CONF_DEVICE_ID = "device_id"
CONF_REGION = "region"

# API Region
DEFAULT_REGION = "EU"
REGIONS = {
    "EU": "https://openapi.tuyaeu.com",
    "US": "https://openapi.tuyaus.com",
    "CN": "https://openapi.tuyacn.com",
    "IN": "https://openapi.tuyain.com"
}

# API Paths
TOKEN_PATH = "/v1.0/token?grant_type=1"
DEVICE_DATA_PATH = "/v2.0/cloud/thing/{device_id}/shadow/properties"
DEVICE_COMMAND_PATH = "/v1.0/devices/{device_id}/commands"

# Device Info
DEFAULT_NAME = "Lunna Heat Pump"
DEFAULT_MANUFACTURER = "Tuya"
DEFAULT_MODEL = "Heat Pump"
DEFAULT_ICON = "mdi:hvac"

# Error Messages
ERROR_AUTH = "Authentication failed"
ERROR_CONN = "Failed to connect"
ERROR_TIMEOUT = "Connection timeout"

# Current values
CURRENT_USER = "MatsBerggren"
CURRENT_TIME = "2025-05-29 14:10:10"

# Sensor Types - Updated for Lunna LT-XXXX heat pump format
SENSOR_TYPES: Dict[str, Dict[str, Any]] = {
    # Direct mappable sensors from API
    "target_temp": {
        "key": "heat_settemp",
        "name": "Target Temperature",
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "max_temp_setting": {
        "key": "heat_settempup", 
        "name": "Max Temperature Setting",
        "unit": "°C",
        "icon": "mdi:thermometer-high",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "min_temp_setting": {
        "key": "heat_settemplow",
        "name": "Min Temperature Setting", 
        "unit": "°C",
        "icon": "mdi:thermometer-low",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    # Temperature sensors from decoded pg60_status data (mapped to Tuya app)
    "dhw_temp": {
        "key": "pg60_status_0",  # Index 0 = DHW temp
        "name": "DHW Temperature",
        "unit": "°C",
        "icon": "mdi:water-thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "btw_temp": {
        "key": "pg60_status_1",  # Index 1 = BTW temp
        "name": "BTW Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer-water",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "btw_inlet_temp": {
        "key": "pg60_status_2",  # Index 2 = BTW inlet temp  
        "name": "BTW Inlet Temperature",
        "unit": "°C",
        "icon": "mdi:pipe-in",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "btw_outlet_temp": {
        "key": "pg60_status_3",  # Index 3 = BTW outlet temp
        "name": "BTW Outlet Temperature",
        "unit": "°C",
        "icon": "mdi:pipe-out",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "heating_coil_temp": {
        "key": "pg60_status_4",  # Index 4 = Heating coil temp
        "name": "Heating Coil Temperature",
        "unit": "°C",
        "icon": "mdi:radiator",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "cooling_coil_temp": {
        "key": "pg60_status_5",  # Index 5 = Cooling coil temp
        "name": "Cooling Coil Temperature",
        "unit": "°C",
        "icon": "mdi:air-conditioner",
        "device_class": "temperature", 
        "state_class": "measurement",
        "enabled_default": False,
    },
    "exhaust_coil_temp": {
        "key": "pg60_status_6",  # Index 6 = Exhaust coil temp
        "name": "Exhaust Coil Temperature",
        "unit": "°C",
        "icon": "mdi:pipe-leak",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "evap_temp": {
        "key": "pg60_status_7",  # Index 7 = Evap temp
        "name": "Evaporator Temperature", 
        "unit": "°C",
        "icon": "mdi:snowflake-thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "ambient_temp": {
        "key": "pg60_status_8",  # Index 8 = Ambient temp
        "name": "Ambient Temperature", 
        "unit": "°C",
        "icon": "mdi:sun-thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "expansion_valve": {
        "key": "pg60_status_9",  # Index 9 = Expansion valve
        "name": "Expansion Valve Position",
        "unit": "STP",
        "icon": "mdi:pipe-valve",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "evi_inlet_temp": {
        "key": "pg60_status_10",  # Index 10 = EVI inlet temp
        "name": "EVI Inlet Temperature", 
        "unit": "°C",
        "icon": "mdi:pipe-in",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },    
    "solar_water_temp": {
        "key": "pg60_status_11",  # Index 11 = Solar water temp
        "name": "Solar Water Temperature", 
        "unit": "°C",
        "icon": "mdi:solar-power",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },    
    "ipm_temp": {
        "key": "pg60_status_12",  # Index 12 = IPM temp
        "name": "IPM Temperature", 
        "unit": "°C",
        "icon": "mdi:chip",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },    
    "comp_freq": {
        "key": "pg60_status_13",  # Index 13 = Compressor frequency
        "name": "Compressor Frequency", 
        "unit": "Hz",
        "icon": "mdi:engine",
        "state_class": "measurement",
        "enabled_default": True,
    },    
    "comp_current": {
        "key": "pg60_status_14",  # Index 14 = Compressor current
        "name": "Compressor Current", 
        "unit": "A",
        "icon": "mdi:current-ac",
        "device_class": "current",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "comp_type": {
        "key": "pg60_status_15",  # Index 15 = Compressor type
        "name": "Compressor Type", 
        "unit": "",  # No unit for compressor type (numeric identifier)
        "icon": "mdi:engine-outline",
        "state_class": "measurement",
        "enabled_default": False,
    }, 
    "evi_outlet_temp": {
        "key": "pg60_status_16",  # Index 16 = EVI outlet temp
        "name": "EVI Outlet Temperature", 
        "unit": "°C",
        "icon": "mdi:pipe-out",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "evi_valve": {
        "key": "pg60_status_17",  # Index 17 = EVI valve position
        "name": "EVI Valve Position", 
        "unit": "STP",
        "icon": "mdi:pipe-valve",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "dc_voltage": {
        "key": "pg60_status_18",  # Index 18 = DC voltage
        "name": "DC Voltage", 
        "unit": "V",  
        "icon": "mdi:lightning-bolt",
        "device_class": "voltage",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "dc_voltage_a": {
        "key": "pg60_status_19",  # Index 19 = DC voltage A
        "name": "DC Voltage A", 
        "unit": "V",  
        "icon": "mdi:lightning-bolt",
        "device_class": "voltage",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "dc_voltage_b": {
        "key": "pg60_status_20",  # Index 20 = DC voltage B
        "name": "DC Voltage B", 
        "unit": "V",  
        "icon": "mdi:lightning-bolt",
        "device_class": "voltage",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "l_pressure": {
        "key": "pg60_status_21",  # Index 21 = Low pressure
        "name": "Low Pressure", 
        "unit": "bar",  
        "icon": "mdi:gauge-low",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "h_pressure": {
        "key": "pg60_status_22",  # Index 22 = High pressure
        "name": "High Pressure", 
        "unit": "bar",  
        "icon": "mdi:gauge-high",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "l_temp": {
        "key": "pg60_status_23",  # Index 23 = Low temperature
        "name": "Low Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "h_temp": {
        "key": "pg60_status_24",  # Index 24 = High temperature
        "name": "High Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "ground_in_temp": {
        "key": "pg60_status_25",  # Index 25 = Ground inlet temp
        "name": "Ground Inlet Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer-earth",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "ground_out_temp": {
        "key": "pg60_status_26",  # Index 26 = Ground outlet temp
        "name": "Ground Outlet Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer-earth",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "pump_operation_hour": {
        "key": "pg60_status_27",  # Index 27 = Pump operation hours
        "name": "Pump Operation Hours", 
        "unit": "h",
        "icon": "mdi:pump",
        "device_class": "duration",
        "state_class": "total_increasing",
        "enabled_default": True,
    },
    "comp_operation_hour": {
        "key": "pg60_status_28",  # Index 28 = Compressor operation hours
        "name": "Compressor Operation Hours", 
        "unit": "h",
        "icon": "mdi:engine",
        "device_class": "duration",
        "state_class": "total_increasing",
        "enabled_default": True,
    },
    "btw_add1operation_hour": {
        "key": "pg60_status_29",  # Index 29 = BTW add1 operation hour
        "name": "BTW Add1 Operation Hours", 
        "unit": "h",
        "icon": "mdi:water-pump",
        "device_class": "duration",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "btw_add2operation_hour": {
        "key": "pg60_status_30",  # Index 30 = BTW add2 operation hour
        "name": "BTW Add2 Operation Hours", 
        "unit": "h",
        "icon": "mdi:water-pump",
        "device_class": "duration",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "dhw_add_operation_hour": {
        "key": "pg60_status_31",  # Index 31 = DHW add operation hour
        "name": "DHW Add Operation Hours", 
        "unit": "h",
        "icon": "mdi:water-boiler",
        "device_class": "duration",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "pump_operation_times": {
        "key": "pg60_status_32",  # Index 32 = Pump operation times
        "name": "Pump Operation Cycles", 
        "unit": "",
        "icon": "mdi:counter",
        "state_class": "total_increasing",
        "enabled_default": True,
    },
    "comp_operation_times": {
        "key": "pg60_status_33",  # Index 33 = Comp operation times
        "name": "Compressor Operation Cycles", 
        "unit": "",
        "icon": "mdi:counter",
        "state_class": "total_increasing",
        "enabled_default": True,
    },
    "btw_add1operation_times": {
        "key": "pg60_status_34",  # Index 34 = BTW add1 operation times
        "name": "BTW Add1 Operation Cycles", 
        "unit": "",
        "icon": "mdi:counter",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "btw_add2operation_times": {
        "key": "pg60_status_35",  # Index 35 = BTW add2 operation times
        "name": "BTW Add2 Operation Cycles", 
        "unit": "",
        "icon": "mdi:counter",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "dhw_add_operation_times": {
        "key": "pg60_status_36",  # Index 36 = DHW add operation times
        "name": "DHW Add Operation Cycles", 
        "unit": "",
        "icon": "mdi:counter",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "dxpump_operation_hour": {
        "key": "pg60_status_37",  # Index 37 = DX pump operation hour
        "name": "DX Pump Operation Hours", 
        "unit": "h",
        "icon": "mdi:pump-off",
        "device_class": "duration",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "dxpump_operation_times": {
        "key": "pg60_status_38",  # Index 38 = DX pump operation times
        "name": "DX Pump Operation Cycles", 
        "unit": "",
        "icon": "mdi:counter",
        "state_class": "total_increasing",
        "enabled_default": False,
    },
    "ac_current": {
        "key": "pg60_status_39",  # Index 39 = AC current
        "name": "AC Current", 
        "unit": "A",
        "icon": "mdi:current-ac",
        "device_class": "current",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "ac_voltage": {
        "key": "pg60_status_40",  # Index 40 = AC voltage
        "name": "AC Voltage", 
        "unit": "V",
        "icon": "mdi:lightning-bolt",
        "device_class": "voltage",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "power": {
        "key": "pg60_status_41",  # Index 41 = Power
        "name": "Power", 
        "unit": "W",
        "icon": "mdi:flash",
        "device_class": "power",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "heating_capacity": {
        "key": "pg60_status_42",  # Index 42 = Heating capacity
        "name": "Heating Capacity", 
        "unit": "W",
        "icon": "mdi:heating-coil",
        "device_class": "power",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "cop": {
        "key": "pg60_status_43",  # Index 43 = COP
        "name": "COP", 
        "unit": "",
        "icon": "mdi:percent",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "water_flow": {
        "key": "pg60_status_44",  # Index 44 = Water flow
        "name": "Water Flow", 
        "unit": "m³/h",
        "icon": "mdi:waves",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "heating_zone_2_temp": {
        "key": "pg60_status_45",  # Index 45 = Heating zone 2 temp
        "name": "Heating Zone 2 Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer-lines",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "heating_zone_3_temp": {
        "key": "pg60_status_46",  # Index 46 = Heating zone 3 temp
        "name": "Heating Zone 3 Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer-lines",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "heating_zone_2_valve": {
        "key": "pg60_status_47",  # Index 47 = Heating zone 2 valve
        "name": "Heating Zone 2 Valve", 
        "unit": "%",
        "icon": "mdi:valve",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "heating_zone_3_valve": {
        "key": "pg60_status_48",  # Index 48 = Heating zone 3 valve
        "name": "Heating Zone 3 Valve", 
        "unit": "%",
        "icon": "mdi:valve",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "antifreeze_temperature": {
        "key": "pg60_status_49",  # Index 49 = Antifreeze temperature
        "name": "Antifreeze Temperature", 
        "unit": "°C",
        "icon": "mdi:snowflake-alert",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "total_outlet_water_temperature": {
        "key": "pg60_status_50",  # Index 50 = Total outlet water temperature
        "name": "Total Outlet Water Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer-water",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "main_ver": {
        "key": "pg60_status_51",  # Index 51 = Main Ver.
        "name": "Main Version", 
        "unit": "",
        "icon": "mdi:information-outline",
        "state_class": "measurement",
        "enabled_default": False,
    },
    
    # Temperature sensors from decoded pg60_group1 data  
    "tank_temp": {
        "key": "pg60_group1_0",  # Index 0 = 56°C
        "name": "Tank Temperature",
        "unit": "°C", 
        "icon": "mdi:water-thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "group1_temp_3": {
        "key": "pg60_group1_3",  # Index 3 = 20°C
        "name": "Group1 Temperature 3", 
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "high_temp": {
        "key": "pg60_group1_5",  # Index 5 = 45°C
        "name": "High Temperature",
        "unit": "°C",
        "icon": "mdi:thermometer-chevron-up",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    }
}

# Binary Sensor Types - Updated for actual API response
BINARY_SENSOR_TYPES = {
    "fault": {
        "key": "fault",
        "name": "Fault Status",
        "device_class": "problem",
    },
    "extra_fault": {
        "key": "extra_fault", 
        "name": "Extra Fault Status",
        "device_class": "problem",
    },
    # Legacy sensors (kept for compatibility)
    "protect_flag": {
        "key": "protect_flag",
        "name": "Protection Status",
        "device_class": "safety",
    },
    "freeze": {
        "key": "freeze",
        "name": "Freeze Status",
        "device_class": "cold",
    },
    "defrost": {
        "key": "defrost",
        "name": "Defrost Status",
        "device_class": "heat",
    },
    "pump_sta": {
        "key": "pump_sta",
        "name": "Pump Status",
        "device_class": "running",
    },
    "valve": {
        "key": "valve",
        "name": "Valve Status", 
        "device_class": "opening",
    },
    "fault_flag": {
        "key": "fault_flag",
        "name": "Fault Flag",
        "device_class": "problem",
    },
}

# Switch Types - Updated for actual API response
SWITCH_TYPES = {
    "switch": {
        "key": "switch",
        "name": "Power",
        "icon": "mdi:power",
    },
    # Legacy switches (kept for compatibility)
    "mute": {
        "key": "mute", 
        "name": "Mute",
        "icon": "mdi:volume-off",
    },
    "holiday_sw": {
        "key": "holiday_sw",
        "name": "Holiday Mode", 
        "icon": "mdi:beach",
    },
}

# Number Types - Updated for actual API response
NUMBER_TYPES: Dict[str, Dict[str, Any]] = {
    "heat_settemp": {
        "key": "heat_settemp",
        "name": "Target Temperature",
        "unit": "°C",
        "min": 10,
        "max": 60,
        "step": 1,
        "icon": "mdi:thermometer",
    },
    "heat_settempup": {
        "key": "heat_settempup", 
        "name": "Max Temperature Setting",
        "unit": "°C",
        "min": 10,
        "max": 80,
        "step": 1,
        "icon": "mdi:thermometer-high",
        "note": "May not be changeable on all heat pump models"
    },
    "heat_settemplow": {
        "key": "heat_settemplow",
        "name": "Min Temperature Setting",
        "unit": "°C", 
        "min": 0,
        "max": 60,
        "step": 1,
        "icon": "mdi:thermometer-low",
        "note": "May not be changeable on all heat pump models"
    },
}

# Select Types - Updated for actual API response  
SELECT_TYPES: Dict[str, Dict[str, Any]] = {
    "mode": {
        "key": "mode",
        "name": "Work Mode",
        "icon": "mdi:air-conditioner", 
        "options": ["heat", "cool", "auto", "hot_water", "cool_hot_water", "heat_hot_water", "auto_dhw"]
    },
    "sample_fre_set": {
        "key": "sample_fre_set",
        "name": "Sample Frequency",
        "icon": "mdi:sine-wave",
        "options": ["0", "1", "2", "3"]  # Exempel - behöver verifieras
    }
}
