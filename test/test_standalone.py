#!/usr/bin/env python3
"""
Fristående test av Lunna Heat Pump integration
Kör coordinator-logiken utan Home Assistant dependencies

ANVÄNDNING:
1. Dina credentials är redan konfigurerade nedan
2. Kör: python test/test_standalone.py  
3. Välj "1. Quick test" för snabb testning med fasta värden

ALTERNATIV:
- Quick test: Använder fasta credentials automatiskt
- Real API test: Låter dig mata in credentials manuellt  
- Mock test: Kör med simulerad data
"""

import asyncio
import logging
import time
import hmac
import hashlib
import requests
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

# Import SENSOR_TYPES from const.py to match Home Assistant behavior
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'custom_components', 'lunna_heat_pump'))

try:
    from const import SENSOR_TYPES, BINARY_SENSOR_TYPES, SWITCH_TYPES, SELECT_TYPES, NUMBER_TYPES
    print("✅ Imported sensor definitions from const.py")
except ImportError as e:
    print(f"❌ Could not import from const.py: {e}")
    # Fallback - basic sensor types
    SENSOR_TYPES = {
        "target_temp": {"key": "heat_settemp", "name": "Target Temperature", "unit": "°C"},
        "l_pressure": {"key": "pg60_status_18", "name": "Low Pressure", "unit": ""},
        "h_pressure": {"key": "pg60_status_19", "name": "High Pressure", "unit": ""},
    }
    BINARY_SENSOR_TYPES = {"fault": {"key": "fault", "name": "Fault Status"}}
    SWITCH_TYPES = {"switch": {"key": "switch", "name": "Power"}}
    SELECT_TYPES = {"mode": {"key": "mode", "name": "Work Mode"}}
    NUMBER_TYPES = {"heat_settemp": {"key": "heat_settemp", "name": "Target Temperature", "unit": "°C"}}

# ===== FASTA TEST-VÄRDEN =====
# ÄNDRA DESSA TILL DINA RIKTIGA VÄRDEN
TEST_CONFIG = {
    "access_id": "g74mt34aehe9s4pvuxvj",
    "access_key": "ca16af18910e4617b85083ee5e967ee3", 
    "device_id": "bf687f126e3950f592qxia",
    "region": "EU"  # EU, US, CN, eller IN
}

# Eller sätt dem direkt här för enkel testing:
ACCESS_ID = "g74mt34aehe9s4pvuxvj"
ACCESS_KEY = "ca16af18910e4617b85083ee5e967ee3"
DEVICE_ID = "bf687f126e3950f592qxia" 
REGION = "EU"

# Sätt upp logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Mock alla Home Assistant imports
class UpdateFailed(Exception):
    pass

class ConfigEntryAuthFailed(Exception):
    pass

# Constants från const.py (kopierat för att undvika import)
DOMAIN = "lunna_heat_pump"
DEFAULT_SCAN_INTERVAL = 3
REGIONS = {
    "EU": "https://openapi.tuyaeu.com",
    "US": "https://openapi.tuyaus.com", 
    "CN": "https://openapi.tuyacn.com",
    "IN": "https://openapi.tuyain.com"
}

TOKEN_PATH = "/v1.0/token?grant_type=1"
DEVICE_DATA_PATH = "/v2.0/cloud/thing/{device_id}/shadow/properties"
DEFAULT_NAME = "Lunna Heat Pump"

# Updated sensor types that match actual API response
SENSOR_TYPES = {
    # Direct mappable sensors from API
    "target_temp": {"key": "heat_settemp", "name": "Target Temperature", "unit": "°C"},
    "max_temp_setting": {"key": "heat_settempup", "name": "Max Temperature Setting", "unit": "°C"},
    "min_temp_setting": {"key": "heat_settemplow", "name": "Min Temperature Setting", "unit": "°C"},
    # Temperature sensors from decoded pg60_status data
    "ambient_temp": {"key": "pg60_status_0", "name": "Ambient Temperature", "unit": "°C"},
    "inlet_water_temp": {"key": "pg60_status_1", "name": "Inlet Water Temperature", "unit": "°C"},
    "outlet_water_temp": {"key": "pg60_status_2", "name": "Outlet Water Temperature", "unit": "°C"},
    "water_setpoint": {"key": "pg60_status_3", "name": "Water Setpoint", "unit": "°C"},
    "temp_sensor_5": {"key": "pg60_status_5", "name": "Temperature Sensor 5", "unit": "°C"},
    "temp_sensor_6": {"key": "pg60_status_6", "name": "Temperature Sensor 6", "unit": "°C"},
    "temp_sensor_7": {"key": "pg60_status_7", "name": "Temperature Sensor 7", "unit": "°C"},
    "temp_sensor_8": {"key": "pg60_status_8", "name": "Temperature Sensor 8", "unit": "°C"},
    # Temperature sensors from decoded pg60_group1 data
    "tank_temp": {"key": "pg60_group1_0", "name": "Tank Temperature", "unit": "°C"},
    "group1_temp_3": {"key": "pg60_group1_3", "name": "Group1 Temperature 3", "unit": "°C"},
    "high_temp": {"key": "pg60_group1_5", "name": "High Temperature", "unit": "°C"},
    # Compressor frequency from pg60_status
    "comp_freq": {"key": "pg60_status_9", "name": "Compressor Frequency", "unit": "Hz"},
}

BINARY_SENSOR_TYPES = {
    "fault": {"key": "fault", "name": "Fault Status"},
    "extra_fault": {"key": "extra_fault", "name": "Extra Fault Status"}
}

SWITCH_TYPES = {
    "switch": {"key": "switch", "name": "Power"}
}

SELECT_TYPES = {
    "mode": {"key": "mode", "name": "Work Mode", "options": ["heat", "cool", "auto"]}
}

NUMBER_TYPES = {
    "heat_settemp": {"key": "heat_settemp", "name": "Target Temperature", "unit": "°C"},
    "heat_settempup": {"key": "heat_settempup", "name": "Max Temperature Setting", "unit": "°C"},
    "heat_settemplow": {"key": "heat_settemplow", "name": "Min Temperature Setting", "unit": "°C"}
}

class SimpleTuyaCoordinator:
    """Förenklad version av TuyaScaleDataUpdateCoordinator"""
    
    def __init__(self, access_id: str, access_key: str, device_id: str, region: str):
        self.access_id = access_id
        self.access_key = access_key
        self.device_id = device_id
        self.region = region.upper()
        self.api_endpoint = REGIONS.get(self.region, REGIONS["EU"])
        self.access_token = None
        self.device_name = DEFAULT_NAME
        self.is_online = True
        self.data = None
        self.last_update_success = False
        
        logger.info(f"🔧 Coordinator initialized - Region: {self.region}, Endpoint: {self.api_endpoint}")
    
    def _calculate_sign(self, t: str, path: str, access_token: str = "", method: str = "GET", body: str = ""):
        """Beräkna API-signatur"""
        str_to_sign = []
        str_to_sign.append(method)
        str_to_sign.append(hashlib.sha256(body.encode('utf8') if body else ''.encode('utf8')).hexdigest())
        str_to_sign.append("")
        str_to_sign.append(path)
        str_to_sign = '\n'.join(str_to_sign)
        
        message = self.access_id
        if access_token:
            message += access_token
        message += t + str_to_sign
        
        signature = hmac.new(
            self.access_key.encode('utf-8'),
            message.encode('utf-8'),
            hashlib.sha256
        ).hexdigest().upper()
        
        return signature
    
    async def _get_token(self) -> bool:
        """Hämta access token från Tuya API"""
        try:
            t = str(int(time.time() * 1000))
            sign = self._calculate_sign(t, TOKEN_PATH)
            
            headers = {
                'client_id': self.access_id,
                'sign': sign,
                't': t,
                'sign_method': 'HMAC-SHA256'
            }
            
            url = f"{self.api_endpoint}{TOKEN_PATH}"
            logger.info(f"🔑 Getting token from: {url}")
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code != 200:
                logger.error(f"❌ Token request failed: {response.status_code}")
                raise ConfigEntryAuthFailed("Authentication failed")
            
            result = response.json()
            if not result.get('success', False):
                logger.error(f"❌ Token request unsuccessful: {result}")
                raise ConfigEntryAuthFailed("Authentication failed")
            
            self.access_token = result['result']['access_token']
            logger.info("✅ Access token received")
            return True
            
        except Exception as err:
            logger.error(f"❌ Error getting token: {err}")
            raise
    
    async def get_device_info(self):
        """Hämta enhetsinformation (förenklad)"""
        try:
            if not self.access_token:
                await self._get_token()
            
            # För nu, använd bara default name
            self.device_name = f"{DEFAULT_NAME} ({self.device_id[:8]}...)"
            logger.info(f"📱 Device name set: {self.device_name}")
            
        except Exception as err:
            logger.error(f"❌ Error getting device info: {err}")
            raise
    
    def _decode_pg60_data(self, b64_data, property_name):
        """Decode base64 pg60 data into individual sensor values"""
        try:
            import base64
            import struct
            
            raw_data = base64.b64decode(b64_data)
            decoded_values = {}
            
            # Decode as big-endian 32-bit integers
            for i in range(0, min(len(raw_data), 240), 4):  # Limit to reasonable size
                if i + 4 <= len(raw_data):
                    index = i // 4
                    value = struct.unpack('>I', raw_data[i:i+4])[0]  # Big-endian
                    
                    # Only include reasonable temperature/sensor values (0-500 range)
                    if 0 <= value <= 500:
                        key = f"{property_name}_{index}"
                        decoded_values[key] = value
                        
            logger.debug(f"🔓 Decoded {property_name}: {decoded_values}")
            return decoded_values
            
        except Exception as e:
            logger.warning(f"⚠️ Failed to decode {property_name}: {e}")
            return {}

    async def async_refresh(self):
        """Hämta data från Tuya API"""
        try:
            if not self.access_token:
                await self._get_token()

            t = str(int(time.time() * 1000))
            path = DEVICE_DATA_PATH.format(device_id=self.device_id)
            sign = self._calculate_sign(t, path, self.access_token)
            
            headers = {
                'client_id': self.access_id,
                'access_token': self.access_token,
                'sign': sign,
                't': t,
                'sign_method': 'HMAC-SHA256',
            }
            
            url = f"{self.api_endpoint}{path}"
            logger.info(f"📡 Fetching data from: {url}")
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 401:
                logger.info("🔄 Token expired, refreshing...")
                self.access_token = None
                return await self.async_refresh()
            
            if response.status_code != 200:
                raise UpdateFailed(f"HTTP error {response.status_code}")
            
            result = response.json()
            if not result.get('success', False):
                msg = result.get('msg', '')
                if 'token' in msg.lower():
                    self.access_token = None
                    return await self.async_refresh()
                raise UpdateFailed(f"API error: {msg}")
            
            # Process data
            current_time = int(time.time() * 1000)
            properties = result.get('result', {}).get('properties', [])
            
            logger.info(f"📊 Received {len(properties)} properties from API")
            
            if properties:
                # Online/offline detection
                latest_timestamp = max(prop.get('time', 0) for prop in properties)
                time_diff = current_time - latest_timestamp
                tolerance_ms = (DEFAULT_SCAN_INTERVAL * 60 * 1000) + (60 * 1000)  # scan interval + 1 min
                
                self.is_online = time_diff <= tolerance_ms
                logger.info(f"📡 Device {'ONLINE' if self.is_online else 'OFFLINE'} - data age: {time_diff//1000}s")
            else:
                self.is_online = False
                logger.warning("📡 Device OFFLINE - no properties")
            
            # Process properties
            data = {}
            for prop in properties:
                code = prop['code']
                value = prop['value']
                timestamp = prop.get('time', 0)
                value_type = prop.get('type', '')
                
                data[code] = {
                    'value': value,
                    'timestamp': timestamp,
                    'type': value_type,
                    'last_update': datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S')
                }
                
                # Decode pg60 data if present
                if code.startswith("pg60_") and isinstance(value, str):
                    decoded_values = self._decode_pg60_data(value, code)
                    for decoded_key, decoded_value in decoded_values.items():
                        data[decoded_key] = {
                            'value': decoded_value,
                            'timestamp': timestamp,
                            'type': 'decoded_temperature',
                            'last_update': datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S')
                        }
                
                logger.debug(f"  📋 {code}: {value} ({value_type})")
            
            self.data = data
            self.last_update_success = True
            
            logger.info(f"✅ Data update successful - Keys: {list(data.keys())}")
            return data
            
        except Exception as err:
            self.is_online = False
            self.last_update_success = False
            logger.error(f"❌ Data update failed: {err}")
            raise

def simulate_sensor_values(data: Dict[str, Any]):
    """Simulera hur alla entiteter skulle processas i Home Assistant (matchar sensor.py logik)"""
    logger.info("\n🧮 Simulating Home Assistant entity processing...")
    
    # Regular sensors - använd samma logik som TuyaHeatpumpSensor.native_value
    logger.info("\n📊 SENSORS:")
    sensor_count = 0
    for sensor_type, config in SENSOR_TYPES.items():
        if sensor_type == 'calculated_power':
            # Special case - calculated from voltage and current (matchar _calculate_power)
            voltage = None
            current = None
            
            if 'ac_vol' in data:
                voltage = data['ac_vol']['value']
                if isinstance(voltage, (int, float)):
                    voltage = voltage
            
            if 'ac_curr' in data:
                current = data['ac_curr']['value']
                if isinstance(current, (int, float)):
                    current = current  # Ingen division längre!
            
            if voltage is not None and current is not None:
                power = voltage * current
                logger.info(f"  ⚡ {sensor_type}: {voltage}V × {current}A = {round(power, 2)}W")
                sensor_count += 1
            else:
                logger.info(f"  ❌ {sensor_type}: Cannot calculate (V={voltage}, I={current})")
                
        elif config["key"] in data:
            raw_value = data[config["key"]]['value']
            
            # Använd samma logik som sensor.py - returnera värdet direkt (ingen konvertering)
            processed_value = raw_value
                
            unit_str = config.get('unit', '')
            logger.info(f"  ✅ {config['name']:<30} | {sensor_type:<20} | {processed_value} {unit_str}")
            sensor_count += 1
        else:
            logger.info(f"  ❌ {config['name']:<30} | {sensor_type:<20} | No data available")
    
    # Binary sensors
    logger.info(f"\n🚨 BINARY SENSORS:")
    binary_count = 0
    for sensor_type, config in BINARY_SENSOR_TYPES.items():
        if config["key"] in data:
            raw_value = data[config["key"]]['value']
            # Convert to boolean (0 = False, >0 = True for bitmap)
            bool_value = bool(raw_value) if isinstance(raw_value, (int, float)) else raw_value
            logger.info(f"  ✅ {config['name']:<30} | {sensor_type:<20} | {raw_value} → {bool_value}")
            binary_count += 1
        else:
            logger.info(f"  ❌ {config['name']:<30} | {sensor_type:<20} | No data available")
    
    # Switches  
    logger.info(f"\n🔘 SWITCHES:")
    switch_count = 0
    for switch_type, config in SWITCH_TYPES.items():
        if config["key"] in data:
            raw_value = data[config["key"]]['value']
            state = "ON" if raw_value else "OFF"
            logger.info(f"  ✅ {config['name']:<30} | {switch_type:<20} | {raw_value} → {state}")
            switch_count += 1
        else:
            logger.info(f"  ❌ {config['name']:<30} | {switch_type:<20} | No data available")
    
    # Selects
    logger.info(f"\n📋 SELECTS:")
    select_count = 0
    for select_type, config in SELECT_TYPES.items():
        if config["key"] in data:
            raw_value = data[config["key"]]['value']
            logger.info(f"  ✅ {config['name']:<30} | {select_type:<20} | '{raw_value}'")
            select_count += 1
        else:
            logger.info(f"  ❌ {select_type}: No data available")
    
    # Numbers
    logger.info(f"\n🔢 NUMBERS:")
    number_count = 0
    for number_type, config in NUMBER_TYPES.items():
        if config["key"] in data:
            raw_value = data[config["key"]]['value']
            logger.info(f"  ✅ {number_type}: {raw_value} {config['unit']}")
            number_count += 1
        else:
            logger.info(f"  ❌ {number_type}: No data available")
    
    # Summary
    total_possible = len(SENSOR_TYPES) + len(BINARY_SENSOR_TYPES) + len(SWITCH_TYPES) + len(SELECT_TYPES) + len(NUMBER_TYPES)
    total_available = sensor_count + binary_count + switch_count + select_count + number_count
    
    logger.info(f"\n📈 SUMMARY:")
    logger.info(f"  📊 Sensors: {sensor_count}/{len(SENSOR_TYPES)}")
    logger.info(f"  🚨 Binary Sensors: {binary_count}/{len(BINARY_SENSOR_TYPES)}")
    logger.info(f"  🔘 Switches: {switch_count}/{len(SWITCH_TYPES)}")
    logger.info(f"  📋 Selects: {select_count}/{len(SELECT_TYPES)}")
    logger.info(f"  🔢 Numbers: {number_count}/{len(NUMBER_TYPES)}")
    logger.info(f"  🎯 TOTAL: {total_available}/{total_possible} entities would have data")

# Parameter mappning för pg60_group1
PG60_GROUP1_PARAMETERS = {
    0: "Värme börvärde",
    1: "Kyla börvärde", 
    2: "VV börvärde",
    3: "Kurva lutning",
    4: "Kurva offset",
    5: "Max framledning",
    6: "Min framledning",
    7: "Max retur",
    8: "Komfortläge",
    9: "Semesterläge",
    10: "Tidsstyrning",
    11: "VV-relaterat",
    12: "VV-relaterat",
    13: "VV-relaterat",
    14: "VV-relaterat",
    15: "VV-relaterat",
    16: "VV-relaterat",
    17: "VV-relaterat",
    18: "VV-relaterat",
    19: "VV-relaterat"
}

# Parameter mappning för pg60_group2
PG60_GROUP2_PARAMETERS = {
    0: "Max kompressor Hz",
    1: "Min kompressor Hz",
    2: "Startfördröjning",
    3: "Stopfördröjning",
    4: "Max ström",
    5: "Max effekt",
    6: "Avfrostning start",
    7: "Avfrostning stopp",
    8: "Avfrostning max tid",
    9: "Pump eftergång"
}

# Parameter mappning för pg60_group3
PG60_GROUP3_PARAMETERS = {
    0: "Modell-ID",
    1: "Firmware major",
    2: "Firmware minor",
    3: "Maskintyp",
    4: "Spänningsklass",
    5: "Köldmedium",
    6: "Sensor-kalibrering",
    7: "Fabrik reset"
}

# Parameter mappning för pg60_group4
PG60_GROUP4_PARAMETERS = {
    0: "Logg-nivå",
    1: "Testläge",
    2: "IO-status",
    3: "Intern state"
}

# Parameter mappning för pg60_status  
PG60_STATUS_PARAMETERS = {
    0: "Varmvatten temperatur",
    1: "BTW temperatur", 
    2: "BTW inlopp temperatur",
    3: "BTW utlopp temperatur",
    4: "Värme spole temperatur",
    5: "Kyl spole temperatur",
    6: "Konvektor spole temperatur",
    7: "Förångare temperatur",
    8: "Omgivnings temperatur",
    9: "Expansionsventil position",
    10: "EVI inlopp temperatur",
    11: "Solvatten temperatur",
    12: "IPM temperatur",
    13: "Kompressor frekvens",
    14: "Kompressor ström",
    15: "Kompressor typ",
    16: "EVI utlopp temperatur",
    17: "EVI ventil position",
    18: "Lågt tryck",
    19: "Högt tryck",
    20: "Låg temperatur",
    21: "Hög temperatur",
    22: "Mark inlopp temperatur",
    23: "Mark utlopp temperatur",
    24: "Pump drifttimmar",
    25: "Kompressor drifttimmar",
    26: "BTW tillägg1 drifttimmar",
    27: "BTW tillägg2 drifttimmar",
    28: "Varmvatten tillägg drifttimmar",
    29: "Pump driftcykler",
    30: "Kompressor driftcykler",
    31: "BTW tillägg1 driftcykler",
    32: "BTW tillägg2 driftcykler",
    33: "Varmvatten tillägg driftcykler",
    34: "DX-pump drifttimmar",
    35: "DX-pump driftcykler",
    36: "Växelström",
    37: "Växelspänning",
    38: "Effekt",
    39: "Värmekapacitet",
    40: "COP",
    41: "Vattenflöde",
    42: "Värmezon 2 temperatur",
    43: "Värmezon 3 temperatur",
    44: "Värmezon 2 ventil",
    45: "Värmezon 3 ventil",
    46: "Frostskydds temperatur",
    47: "Total utlopp vattentemperatur",
    48: "Huvudversion"
}

def get_pg60_parameter_name(key):
    """Hämta parameternamn för pg60 nycklar"""
    import re
    
    # Hantera pg60_group1
    match = re.match(r'pg60_group1_(\d+)', key)
    if match:
        index = int(match.group(1))
        if index in PG60_GROUP1_PARAMETERS:
            return f"({PG60_GROUP1_PARAMETERS[index]})"
        elif 11 <= index <= 19:
            return "(VV-relaterat)"
        elif 20 <= index <= 59:
            return "(Modellberoende)"
    
    # Hantera pg60_group2
    match = re.match(r'pg60_group2_(\d+)', key)
    if match:
        index = int(match.group(1))
        if index in PG60_GROUP2_PARAMETERS:
            return f"({PG60_GROUP2_PARAMETERS[index]})"
        elif 10 <= index <= 19:
            return "(Säkerhetsgränser)"
        elif 20 <= index <= 59:
            return "(Service/OEM)"
    
    # Hantera pg60_group3
    match = re.match(r'pg60_group3_(\d+)', key)
    if match:
        index = int(match.group(1))
        if index in PG60_GROUP3_PARAMETERS:
            return f"({PG60_GROUP3_PARAMETERS[index]})"
        elif 8 <= index <= 59:
            return "(Låsta värden)"
    
    # Hantera pg60_group4
    match = re.match(r'pg60_group4_(\d+)', key)
    if match:
        index = int(match.group(1))
        if index in PG60_GROUP4_PARAMETERS:
            return f"({PG60_GROUP4_PARAMETERS[index]})"
        elif 4 <= index <= 59:
            return "(Debug / ej använda)"
    
    # Hantera pg60_status
    match = re.match(r'pg60_status_(\d+)', key)
    if match:
        index = int(match.group(1))
        if index in PG60_STATUS_PARAMETERS:
            return f"({PG60_STATUS_PARAMETERS[index]})"
        elif 21 <= index <= 29:
            return "(Reserverad)"
        elif 30 <= index <= 59:
            return "(Modellberoende)"
    
    return ""

def format_timestamp(timestamp_str):
    """Formattera tidsstämpel till läsbar form"""
    try:
        if isinstance(timestamp_str, (int, float)):
            dt = datetime.fromtimestamp(timestamp_str / 1000)
        else:
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        
        now = datetime.now()
        if dt.date() == now.date():
            return f"idag {dt.strftime('%H:%M:%S')}"
        else:
            return dt.strftime('%Y-%m-%d %H:%M:%S')
    except:
        return str(timestamp_str)

def display_all_values(data, title="📋 Alla värden från API"):
    """Visa alla värden med detaljerad formatering"""
    print(f"\n{title}")
    print("=" * 80)
    
    # Gruppera värden för bättre presentation
    groups = {
        "🌡️ Temperaturer": [],
        "⚡ Energi & Effekt": [],
        "🔧 Inställningar": [], 
        "📊 Status & Lägen": [],
        "🛠️ System": [],
        "📡 pg60 Avkodade värden": []
    }
    
    # Kategorisera värden
    for key, value in data.items():
        val = value['value']
        val_type = value.get('type', 'unknown')
        timestamp = value.get('last_update', 'okänd tid')
        formatted_time = format_timestamp(timestamp)
        
        # Format värde baserat på typ
        if val_type == 'Integer' and isinstance(val, (int, float)):
            if 'temp' in key.lower() or 'tidr' in key:
                formatted_val = f"{val}°C"
                groups["🌡️ Temperaturer"].append((key, formatted_val, formatted_time, val_type))
            elif 'power' in key.lower() or 'energy' in key.lower():
                formatted_val = f"{val}W" if 'power' in key.lower() else f"{val}kWh"
                groups["⚡ Energi & Effekt"].append((key, formatted_val, formatted_time, val_type))
            elif 'set' in key.lower() or 'target' in key.lower():
                formatted_val = f"{val}" + ("°C" if 'temp' in key.lower() else "")
                groups["🔧 Inställningar"].append((key, formatted_val, formatted_time, val_type))
            elif key.startswith('pg60_'):
                formatted_val = f"{val}" + ("°C" if 'temp' in key.lower() or 'status' in key else "")
                groups["📡 pg60 Avkodade värden"].append((key, formatted_val, formatted_time, val_type))
            else:
                groups["🛠️ System"].append((key, str(val), formatted_time, val_type))
        elif val_type == 'Boolean':
            formatted_val = "PÅ" if val else "AV"
            groups["📊 Status & Lägen"].append((key, formatted_val, formatted_time, val_type))
        elif val_type == 'Enum' or isinstance(val, str):
            groups["📊 Status & Lägen"].append((key, str(val), formatted_time, val_type))
        else:
            groups["🛠️ System"].append((key, str(val), formatted_time, val_type))
    
    # Visa grupperade värden
    total_values = 0
    for group_name, items in groups.items():
        if items:
            print(f"\n{group_name}")
            print("-" * 60)
            
            # Custom sorting för pg60 värden med numeriska suffix
            def smart_sort_key(item):
                key = item[0]  # Första elementet är nyckeln
                
                # Hantera pg60 keys med numeriska suffix
                import re
                if '_' in key and key.startswith('pg60_'):
                    # Dela upp i prefix och numerisk del
                    parts = key.split('_')
                    if len(parts) >= 3 and parts[-1].isdigit():
                        # Bygg ny nyckel med zero-padded nummer
                        base_parts = '_'.join(parts[:-1])
                        number = int(parts[-1])
                        return f"{base_parts}_{number:02d}"  # Zero-pad till 2 siffror
                
                # Standard sortering för andra nycklar
                return key
            
            # Sortera med custom key
            for key, formatted_val, formatted_time, val_type in sorted(items, key=smart_sort_key):
                # Lägg till parameternamn för pg60_group1 och pg60_group2
                param_name = get_pg60_parameter_name(key)
                if param_name:
                    display_key = f"{key:<25} {param_name}"
                else:
                    display_key = f"{key:<25}"
                # Debug: Visa vilka nycklar som får parameternamn
                if key.startswith('pg60_group2') and '2_0' in key or '2_2' in key or '2_10' in key:
                    print(f"DEBUG: {key} -> param_name='{param_name}'")
                print(f"  {display_key} = {formatted_val:<15} | {val_type:<8} | {formatted_time}")
            total_values += len(items)
    
    print(f"\n{'='*80}")
    print(f"📊 Totalt {total_values} värden visade")
    print(f"⏰ Uppdaterad: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

async def test_real_api():
    """Testa med riktiga credentials"""
    print("\n🔥 LUNNA HEAT PUMP - Real API Test")
    print("=" * 60)
    
    # Använd fasta värden eller låt användaren mata in
    use_fixed_values = input("\nAnvänd fasta värden från TEST_CONFIG? (y/n): ").strip().lower() == 'y'
    
    if use_fixed_values:
        access_id = ACCESS_ID
        access_key = ACCESS_KEY
        device_id = DEVICE_ID
        region = REGION
        print(f"\n🔧 Använder fasta värden:")
        print(f"  ACCESS_ID: {access_id[:8]}...")
        print(f"  DEVICE_ID: {device_id}")
        print(f"  REGION: {region}")
    else:
        # Get credentials manually
        print("\nMata in dina Tuya credentials:")
        access_id = input("ACCESS_ID: ").strip()
        access_key = input("ACCESS_KEY: ").strip()  
        device_id = input("DEVICE_ID: ").strip()
        region = input("REGION (EU/US/CN/IN): ").strip()
    
    if not all([access_id, access_key, device_id, region]):
        print("❌ All credentials are required!")
        return
    
    try:
        # Create coordinator
        coordinator = SimpleTuyaCoordinator(access_id, access_key, device_id, region)
        
        # Get device info
        await coordinator.get_device_info()
        
        # Fetch data
        await coordinator.async_refresh()
        
        if coordinator.data:
            print(f"\n🎉 SUCCESS! Received data from your heat pump:")
            print(f"📊 Total properties: {len(coordinator.data)}")
            print(f"📡 Device online: {coordinator.is_online}")
            
            # Visa alla värden med detaljerad formatering
            display_all_values(coordinator.data, "📋 Alla värden från din värmepump")
            
            # Simulate sensor processing
            simulate_sensor_values(coordinator.data)
            
            # Check entity availability  
            print(f"\n🔍 Entity availability analysis:")
            available_count = 0
            total_count = 0
            
            for category_name, entity_types in [
                ("Sensors", SENSOR_TYPES),
                ("Binary Sensors", BINARY_SENSOR_TYPES), 
                ("Switches", SWITCH_TYPES),
                ("Selects", SELECT_TYPES),
                ("Numbers", NUMBER_TYPES)
            ]:
                print(f"\n{category_name}:")
                category_available = 0
                for entity_type, config in entity_types.items():
                    if entity_type == 'calculated_power':
                        has_data = ('ac_vol' in coordinator.data and 'ac_curr' in coordinator.data)
                    else:
                        has_data = config["key"] in coordinator.data
                    
                    if has_data:
                        available_count += 1
                        category_available += 1
                    total_count += 1
                    
                    status = "✅" if has_data else "❌"
                    print(f"  {status} {entity_type}")
                
                print(f"  → {category_available}/{len(entity_types)} available")
            
            print(f"\n📈 TOTAL SUMMARY: {available_count}/{total_count} entities would have data")
            
        else:
            print("❌ No data received from API")
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

def test_mock_data():
    """Testa med mock data"""
    print("\n🧪 LUNNA HEAT PUMP - Mock Data Test")
    print("=" * 60)
    
    # Skapa realistiska mock-värden
    now_timestamp = int(time.time() * 1000)
    mock_data = {
        # Temperaturer
        'tidr': {'value': 22, 'last_update': now_timestamp, 'type': 'Integer'},  # Inomhustemperatur
        'tank_temp': {'value': 55, 'last_update': now_timestamp - 30000, 'type': 'Integer'}, 
        'heat_settemp': {'value': 21, 'last_update': now_timestamp - 60000, 'type': 'Integer'},
        'heat_settempup': {'value': 25, 'last_update': now_timestamp, 'type': 'Integer'},
        'heat_settemplow': {'value': 18, 'last_update': now_timestamp, 'type': 'Integer'},
        
        # Elektriska värden  
        'ac_vol': {'value': 230, 'last_update': now_timestamp - 5000, 'type': 'Integer'},
        'ac_curr': {'value': 45, 'last_update': now_timestamp - 5000, 'type': 'Integer'},  # 4.5A efter /10
        
        # Status och lägen
        'switch': {'value': True, 'last_update': now_timestamp - 120000, 'type': 'Boolean'},
        'mode': {'value': 'heat', 'last_update': now_timestamp - 300000, 'type': 'Enum'},
        'fault': {'value': False, 'last_update': now_timestamp, 'type': 'Boolean'},
        
        # pg60 mock data
        'pg60_status_0': {'value': 23, 'last_update': now_timestamp, 'type': 'Integer'},  # Temp sensor 1
        'pg60_status_1': {'value': 45, 'last_update': now_timestamp, 'type': 'Integer'},  # Temp sensor 2  
        'pg60_status_9': {'value': 35, 'last_update': now_timestamp, 'type': 'Integer'},  # Kompressor freq
    }
    
    print(f"\n🎭 Skapade mock-data med {len(mock_data)} egenskaper")
    
    # Visa mock-data med samma format som riktiga data
    display_all_values(mock_data, "🧪 Mock Data - Simulerade värden")
    
    # Kör sensor-simulering
    print(f"\n🔄 Simulerar sensor-processing...")
    simulate_sensor_values(mock_data)

async def quick_test():
    """Snabb test med fasta credentials - perfekt för utveckling"""
    print("\n⚡ LUNNA HEAT PUMP - Quick Test (Fixed Credentials)")
    print("=" * 60)
    
    # Kontrollera att credentials är satta
    if ACCESS_ID == "ditt_access_id_här":
        print("❌ Du måste sätta dina riktiga credentials i TEST_CONFIG först!")
        print("\n📝 Editera följande variabler längst upp i filen:")
        print("ACCESS_ID = 'din_riktiga_access_id'")
        print("ACCESS_KEY = 'din_riktiga_access_key'")
        print("DEVICE_ID = 'din_riktiga_device_id'")
        return
    
    print(f"🔧 Använder fasta credentials:")
    print(f"  ACCESS_ID: {ACCESS_ID[:8]}...")
    print(f"  DEVICE_ID: {DEVICE_ID}")
    print(f"  REGION: {REGION}")
    
    try:
        # Create coordinator
        coordinator = SimpleTuyaCoordinator(ACCESS_ID, ACCESS_KEY, DEVICE_ID, REGION)
        
        # Get device info
        await coordinator.get_device_info()
        
        # Fetch data
        await coordinator.async_refresh()
        
        if coordinator.data:
            print(f"\n🎉 SUCCESS! Heat pump data received:")
            print(f"📊 Total properties: {len(coordinator.data)}")
            print(f"📡 Device online: {coordinator.is_online}")
            
            # Decode pg60 first if available  
            if "pg60" in coordinator.data:
                print(f"\n🔧 Decoding pg60 data...")
                coordinator._decode_pg60_data()
                pg60_count = len([k for k in coordinator.data.keys() if k.startswith("pg60_")])
                print(f"  • Decoded {pg60_count} pg60 values")
            
            # Visa alla värden med detaljerad formatering
            display_all_values(coordinator.data, "⚡ Quick Test - Alla aktuella värden")
            
        else:
            print("❌ No data received from heat pump")
            
    except Exception as e:
        print(f"❌ Error during quick test: {e}")
        logger.exception("Quick test failed")

async def main():
    """Huvudfunktion"""
    print("🚀 LUNNA HEAT PUMP - Standalone Integration Test")
    print("=" * 60)
    
    choice = input("\nVälj test:\n1. Quick test (fasta credentials)\n2. Test med riktiga API credentials\n3. Test med mock data\n4. Alla tester\nVal (1-4): ").strip()
    
    if choice == '1':
        await quick_test()
    elif choice == '2':
        await test_real_api()
    elif choice == '3':
        test_mock_data()
    elif choice == '4':
        await quick_test()
        await test_real_api()
        test_mock_data()
    else:
        print("❌ Ogiltigt val")
        return
    
    print(f"\n🎉 Test completed!")
    input("\nTryck ENTER för att avsluta...")

if __name__ == "__main__":
    asyncio.run(main())