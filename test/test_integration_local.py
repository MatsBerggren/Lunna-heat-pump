#!/usr/bin/env python3
"""
Lokal test av Lunna Heat Pump integration
Testar coordinator och sensorer utan Home Assistant
"""

import sys
import asyncio
import logging
import os
from datetime import timedelta
from typing import Dict, Any

# Lägg till projektets rot till Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# Mock Home Assistant components
class MockHomeAssistant:
    def __init__(self):
        self.data = {}
        
    async def async_add_executor_job(self, func, *args, **kwargs):
        """Mock för async_add_executor_job"""
        return func(*args, **kwargs)

class MockConfigEntry:
    def __init__(self, data: Dict[str, Any], options: Dict[str, Any] = None):
        self.data = data
        self.options = options or {}
        self.entry_id = "test_entry_id"

# Sätt upp logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Importera våra klasser
try:
    from custom_components.lunna_heat_pump.coordinator import TuyaScaleDataUpdateCoordinator
    from custom_components.lunna_heat_pump.const import (
        CONF_ACCESS_ID, CONF_ACCESS_KEY, CONF_DEVICE_ID, CONF_REGION,
        CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, SENSOR_TYPES
    )
    print("✅ Successfully imported integration components")
except ImportError as e:
    print(f"❌ Failed to import integration: {e}")
    sys.exit(1)

async def test_coordinator():
    """Testa coordinator med riktiga credentials"""
    print("🚀 Starting coordinator test...")
    
    # Be om credentials
    print("\nEnge dina Tuya credentials:")
    access_id = input("ACCESS_ID: ").strip()
    access_key = input("ACCESS_KEY: ").strip()
    device_id = input("DEVICE_ID: ").strip()
    region = input("REGION (EU/US/CN/IN): ").strip().upper()
    
    if not all([access_id, access_key, device_id, region]):
        print("❌ All credentials are required!")
        return
    
    # Skapa mock config entry
    config_data = {
        CONF_ACCESS_ID: access_id,
        CONF_ACCESS_KEY: access_key,
        CONF_DEVICE_ID: device_id,
        CONF_REGION: region,
        CONF_SCAN_INTERVAL: 3
    }
    
    mock_hass = MockHomeAssistant()
    mock_entry = MockConfigEntry(config_data)
    
    print(f"\n📡 Creating coordinator...")
    coordinator = TuyaScaleDataUpdateCoordinator(mock_hass, mock_entry)
    
    try:
        print("🔑 Getting device info...")
        await coordinator.get_device_info()
        print(f"✅ Device name: {coordinator.device_name}")
        
        print("📊 Fetching data from API...")
        await coordinator.async_refresh()
        
        if coordinator.data:
            print(f"✅ Data received! Keys: {list(coordinator.data.keys())}")
            print(f"📈 Online status: {coordinator.is_online}")
            
            # Visa data för varje key
            for key, value in coordinator.data.items():
                print(f"  📋 {key}: {value}")
                
            # Kontrollera vilka sensorer som skulle få data
            print(f"\n🧮 Sensor availability check:")
            for sensor_type in SENSOR_TYPES:
                has_data = sensor_type in coordinator.data
                status = "✅ HAS DATA" if has_data else "❌ NO DATA"
                print(f"  {status} {sensor_type}")
                
        else:
            print("❌ No data received from API")
            
    except Exception as e:
        print(f"❌ Error during test: {e}")
        import traceback
        traceback.print_exc()

async def test_sensor_logic():
    """Testa sensor-logiken med mock data"""
    print("\n🔬 Testing sensor logic with mock data...")
    
    # Skapa mock data som liknar riktigt API-svar
    mock_data = {
        'ac_vol': {'value': 230, 'timestamp': 1640000000000, 'type': 'Integer'},
        'ac_curr': {'value': 45, 'timestamp': 1640000000000, 'type': 'Integer'},  # Kommer delas med 10 = 4.5A
        'in_water_temp': {'value': 450, 'timestamp': 1640000000000, 'type': 'Integer'},  # 45.0°C
        'fault': {'value': False, 'timestamp': 1640000000000, 'type': 'Boolean'},
        'switch': {'value': True, 'timestamp': 1640000000000, 'type': 'Boolean'}
    }
    
    print(f"Mock data created: {list(mock_data.keys())}")
    
    # Simulera sensorvärden
    print("\n📊 Simulated sensor values:")
    for sensor_type, config in SENSOR_TYPES.items():
        if sensor_type in mock_data:
            raw_value = mock_data[sensor_type]['value']
            
            # Applicera samma logik som i sensorn
            if sensor_type in ['in_water_temp', 'out_water_temp', 'tank_temp', 'amb_temp', 
                              'disc_temp', 'back_temp', 'tidr', 'ac_curr', 'flow_rate']:
                if isinstance(raw_value, (int, float)):
                    processed_value = raw_value / 10.0
                else:
                    processed_value = raw_value
            else:
                processed_value = raw_value
                
            print(f"  ✅ {sensor_type}: {raw_value} → {processed_value} {config['unit']}")
        else:
            print(f"  ❌ {sensor_type}: No data")

def main():
    print("🔥 LUNNA HEAT PUMP - Local Integration Test")
    print("=" * 60)
    
    choice = input("\nVälj test:\n1. Test coordinator med riktiga credentials\n2. Test sensor-logik med mock data\n3. Båda\nVal (1-3): ").strip()
    
    if choice in ['1', '3']:
        asyncio.run(test_coordinator())
        
    if choice in ['2', '3']:
        asyncio.run(test_sensor_logic())
    
    print(f"\n🎉 Test completed!")
    input("Tryck ENTER för att avsluta...")

if __name__ == "__main__":
    main()