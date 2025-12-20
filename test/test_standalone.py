#!/usr/bin/env python3
"""
Fristående test av Lunna Heat Pump integration
Kör coordinator-logiken utan Home Assistant dependencies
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
    """Simulera hur alla entiteter skulle processas"""
    logger.info("\n🧮 Simulating entity processing...")
    
    # Regular sensors
    logger.info("\n📊 SENSORS:")
    sensor_count = 0
    for sensor_type, config in SENSOR_TYPES.items():
        if sensor_type == 'calculated_power':
            # Special case - calculated from voltage and current
            voltage = None
            current = None
            
            if 'ac_vol' in data:
                voltage = data['ac_vol']['value']
            if 'ac_curr' in data:
                raw_current = data['ac_curr']['value']
                current = raw_current / 10.0 if isinstance(raw_current, (int, float)) else raw_current
            
            if voltage is not None and current is not None:
                power = voltage * current
                logger.info(f"  ⚡ {sensor_type}: {voltage}V × {current}A = {power:.2f}W")
                sensor_count += 1
            else:
                logger.info(f"  ❌ {sensor_type}: Cannot calculate (V={voltage}, I={current})")
                
        elif config["key"] in data:
            raw_value = data[config["key"]]['value']
            
            # Apply same processing as real sensor
            if config["key"] in ['in_water_temp', 'out_water_temp', 'tank_temp', 'amb_temp', 
                              'disc_temp', 'back_temp', 'tidr', 'ac_curr', 'flow_rate']:
                if isinstance(raw_value, (int, float)):
                    processed_value = raw_value / 10.0
                else:
                    processed_value = raw_value
            else:
                processed_value = raw_value
                
            logger.info(f"  ✅ {sensor_type}: {raw_value} → {processed_value} {config['unit']}")
            sensor_count += 1
        else:
            logger.info(f"  ❌ {sensor_type}: No data available")
    
    # Binary sensors
    logger.info(f"\n🚨 BINARY SENSORS:")
    binary_count = 0
    for sensor_type, config in BINARY_SENSOR_TYPES.items():
        if config["key"] in data:
            raw_value = data[config["key"]]['value']
            # Convert to boolean (0 = False, >0 = True for bitmap)
            bool_value = bool(raw_value) if isinstance(raw_value, (int, float)) else raw_value
            logger.info(f"  ✅ {sensor_type}: {raw_value} → {bool_value}")
            binary_count += 1
        else:
            logger.info(f"  ❌ {sensor_type}: No data available")
    
    # Switches  
    logger.info(f"\n🔘 SWITCHES:")
    switch_count = 0
    for switch_type, config in SWITCH_TYPES.items():
        if config["key"] in data:
            raw_value = data[config["key"]]['value']
            state = "ON" if raw_value else "OFF"
            logger.info(f"  ✅ {switch_type}: {raw_value} → {state}")
            switch_count += 1
        else:
            logger.info(f"  ❌ {switch_type}: No data available")
    
    # Selects
    logger.info(f"\n📋 SELECTS:")
    select_count = 0
    for select_type, config in SELECT_TYPES.items():
        if config["key"] in data:
            raw_value = data[config["key"]]['value']
            logger.info(f"  ✅ {select_type}: '{raw_value}'")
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

async def test_real_api():
    """Testa med riktiga credentials"""
    print("\n🔥 LUNNA HEAT PUMP - Real API Test")
    print("=" * 60)
    
    # Get credentials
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
            
            # Show all properties
            print(f"\n📋 All properties from API:")
            for key, value in coordinator.data.items():
                print(f"  • {key}: {value['value']} ({value['type']}) - {value['last_update']}")
            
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
    print("\n🧪 Testing with mock data...")
    
    mock_data = {
        'ac_vol': {'value': 230, 'timestamp': int(time.time() * 1000), 'type': 'Integer'},
        'ac_curr': {'value': 45, 'timestamp': int(time.time() * 1000), 'type': 'Integer'},  # 4.5A after /10
        'in_water_temp': {'value': 450, 'timestamp': int(time.time() * 1000), 'type': 'Integer'},  # 45.0°C
        'out_water_temp': {'value': 420, 'timestamp': int(time.time() * 1000), 'type': 'Integer'}, # 42.0°C  
        'tank_temp': {'value': 550, 'timestamp': int(time.time() * 1000), 'type': 'Integer'}, # 55.0°C
        'switch': {'value': True, 'timestamp': int(time.time() * 1000), 'type': 'Boolean'},
        'fault': {'value': False, 'timestamp': int(time.time() * 1000), 'type': 'Boolean'}
    }
    
    print(f"Mock data created with {len(mock_data)} properties")
    simulate_sensor_values(mock_data)

async def main():
    """Huvudfunktion"""
    print("🚀 LUNNA HEAT PUMP - Standalone Integration Test")
    print("=" * 60)
    
    choice = input("\nVälj test:\n1. Test med riktiga API credentials\n2. Test med mock data\n3. Båda\nVal (1-3): ").strip()
    
    if choice in ['2', '3']:
        test_mock_data()
        
    if choice in ['1', '3']:
        await test_real_api()
    
    print(f"\n🎉 Test completed!")
    input("\nTryck ENTER för att avsluta...")

if __name__ == "__main__":
    asyncio.run(main())