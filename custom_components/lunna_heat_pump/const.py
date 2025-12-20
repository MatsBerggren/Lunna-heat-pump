"""Constants for the Lunna Heat Pump integration."""
from datetime import timedelta
from homeassistant.const import (
    Platform,
    UnitOfMass,
)

DOMAIN = "lunna_heat_pump"
VERSION = "2.3.4"

PLATFORMS = [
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
SENSOR_TYPES = {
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
        "icon": "mdi:thermometer-water",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "btw_outlet_temp": {
        "key": "pg60_status_3",  # Index 3 = BTW outlet temp
        "name": "BTW Outlet Temperature",
        "unit": "°C",
        "icon": "mdi:thermometer-water",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "heating_coil_temp": {
        "key": "pg60_status_4",  # Index 4 = Heating coil temp
        "name": "Heating Coil Temperature",
        "unit": "°C",
        "icon": "mdi:sun",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "cooling_coil_temp": {
        "key": "pg60_status_5",  # Index 5 = Cooling coil temp
        "name": "Cooling Coil Temperature",
        "unit": "°C",
        "icon": "mdi:snowflake",
        "device_class": "temperature", 
        "state_class": "measurement",
        "enabled_default": False,
    },
    "exhaust_coil_temp": {
        "key": "pg60_status_6",  # Index 6 = Exhaust coil temp
        "name": "Exhaust Coil Temperature",
        "unit": "°C",
        "icon": "mdi:fan",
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
        "icon": "mdi:thermometer-water",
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
        "enabled_default": False,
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
        "icon": "mdi:thermometer-water",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "evi_valve": {
        "key": "pg60_status_17",  # Index 17 = EVI valve position
        "name": "EVI Valve Position", 
        "unit": "",
        "icon": "mdi:pipe-valve",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "l_preassure": {
        "key": "pg60_status_18",  # Index 18 = Low pressure
        "name": "Low Pressure", 
        "unit": "bar",
        "icon": "mdi:gauge",
        "device_class": "pressure",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "h_preassure": {
        "key": "pg60_status_19",  # Index 19 = High pressure
        "name": "High Pressure", 
        "unit": "bar",
        "icon": "mdi:gauge",
        "device_class": "pressure",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "l_temp": {
        "key": "pg60_status_20",  # Index 20 = Low temp
        "name": "Low Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "h_temp": {
        "key": "pg60_status_21",  # Index 21 = High temp
        "name": "High Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "ground_in_temp": {
        "key": "pg60_status_22",  # Index 22 = Ground inlet temp
        "name": "Ground Inlet Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "ground_out_temp": {
        "key": "pg60_status_23",  # Index 23 = Ground outlet temp
        "name": "Ground Outlet Temperature", 
        "unit": "°C",
        "icon": "mdi:thermometer",
        "device_class": "temperature",
        "state_class": "measurement",
        "enabled_default": False,
    },
    "pump_operation_hour": {
        "key": "pg60_status_24",  # Index 24 = Pump operation hours
        "name": "Pump Operation Hours", 
        "unit": "h",
        "icon": "mdi:clock-outline",
        "device_class": "duration",
        "state_class": "measurement",
        "enabled_default": True,
    },
    "comp_operation_hour": {
        "key": "pg60_status_25",  # Index 25 = Compressor operation hours
        "name": "Compressor Operation Hours", 
        "unit": "h",
        "icon": "mdi:clock-outline",
        "device_class": "duration",
        "state_class": "measurement",
        "enabled_default": True,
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
NUMBER_TYPES = {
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
SELECT_TYPES = {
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
