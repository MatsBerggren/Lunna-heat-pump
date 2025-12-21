"""DataUpdateCoordinator for Tuya Heatpump."""
from __future__ import annotations
import logging
import time
import hmac
import hashlib
import requests
import json
import asyncio
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
    DOMAIN,
    VERSION,
    DEFAULT_SCAN_INTERVAL,
    CONF_SCAN_INTERVAL,
    REGIONS,
    TOKEN_PATH,
    DEVICE_DATA_PATH,
    DEVICE_COMMAND_PATH,
    CONF_ACCESS_ID,
    CONF_ACCESS_KEY,
    CONF_DEVICE_ID,
    CONF_REGION,
    ERROR_AUTH,
    ERROR_CONN,
    DEFAULT_NAME,
    DEFAULT_MANUFACTURER,
    DEFAULT_MODEL,
    DEFAULT_ICON,
)

_LOGGER = logging.getLogger(__name__)
_LOGGER.info("🔧 LUNNA HEAT PUMP v%s COORDINATOR LOADED", VERSION)

def make_api_request(url: str, headers: dict, method: str = "GET", data: dict = None) -> requests.Response:
    """Make API request."""
    try:
        if method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=10)
        else:
            response = requests.get(url, headers=headers, timeout=10)
        return response
    except requests.exceptions.Timeout:
        _LOGGER.error("Request timeout for %s", url)
        raise
    except requests.exceptions.RequestException as err:
        _LOGGER.error("Request error for %s: %s", url, err)
        raise

class TuyaScaleDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching Tuya Heatpump data."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        _LOGGER.info("🔧 Initializing Lunna Heat Pump Coordinator v%s", VERSION)
        
        scan_interval = timedelta(
            minutes=config_entry.options.get(
                CONF_SCAN_INTERVAL,
                config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            )
        )
        
        _LOGGER.info("⏰ Scan interval: %s minutes", scan_interval.total_seconds() / 60)

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=scan_interval,
        )
        
        self.access_id = config_entry.data[CONF_ACCESS_ID]
        self.access_key = config_entry.data[CONF_ACCESS_KEY]
        self.device_id = config_entry.data[CONF_DEVICE_ID]
        self.region = config_entry.data[CONF_REGION]
        self.api_endpoint = REGIONS[self.region]
        self.access_token = None
        self.device_name = DEFAULT_NAME  # Standardvärde
        self.is_online = True  # Online-status - anta online från början
        
        _LOGGER.info("🌍 Region: %s, API endpoint: %s", self.region, self.api_endpoint)
        _LOGGER.info("🔑 Device ID: %s", self.device_id)

        # Enhetsinfo - tillfälligt
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, self.device_id)},
            name=self.device_name,
            manufacturer=DEFAULT_MANUFACTURER,
            model=DEFAULT_MODEL,
            sw_version=VERSION,
        )
        
        _LOGGER.info("✅ Coordinator initialized successfully")

    async def get_device_info(self) -> dict:
        """Get device information from Tuya API."""
        try:
            if not self.access_token:
                await self._get_token()

            t = str(int(time.time() * 1000))
            path = f"/v1.0/devices/{self.device_id}"
            sign = self._calculate_sign(t, path, self.access_token)
            
            headers = {
                'client_id': self.access_id,
                'access_token': self.access_token,
                'sign': sign,
                't': t,
                'sign_method': 'HMAC-SHA256',
            }
            
            url = f"{self.api_endpoint}{path}"
            
            _LOGGER.info("Getting device info from API...")
            
            response = await self.hass.async_add_executor_job(
                make_api_request,
                url,
                headers
            )
            
            result = response.json()
            
            if result.get('success', False):
                device_data = result['result']
                self.device_name = device_data.get('name', DEFAULT_NAME)
                product_name = device_data.get('product_name', DEFAULT_MODEL)
                
                _LOGGER.info("Device name set to: %s", self.device_name)
                
                # Uppdatera enhetsinfo
                self.device_info = DeviceInfo(
                    identifiers={(DOMAIN, self.device_id)},
                    name=self.device_name,
                    manufacturer=DEFAULT_MANUFACTURER,
                    model=product_name,
                    sw_version=VERSION,
                )
                return device_data
            else:
                _LOGGER.warning("Failed to get device info, using default name: %s", DEFAULT_NAME)
                return {}
                
        except Exception as err:
            _LOGGER.error("Error getting device info: %s", str(err))
            return {}

    def _calculate_sign(self, t: str, path: str, access_token: str = None, method: str = "GET", body: str = "") -> str:
        """Calculate signature for API requests."""
        # Sträng att signera
        str_to_sign = []
        str_to_sign.append(method)
        str_to_sign.append(hashlib.sha256(body.encode('utf8') if body else ''.encode('utf8')).hexdigest())
        str_to_sign.append("")
        str_to_sign.append(path)
        str_to_sign = '\n'.join(str_to_sign)
        
        # Meddelande
        message = self.access_id
        if access_token:
            message += access_token
        message += t + str_to_sign
        
        # Beräkna signatur
        signature = hmac.new(
            self.access_key.encode('utf-8'),
            message.encode('utf-8'),
            hashlib.sha256
        ).hexdigest().upper()
        
        return signature

    async def _get_token(self) -> bool:
        """Get access token from Tuya API."""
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
            
            response = await self.hass.async_add_executor_job(
                make_api_request,
                url,
                headers
            )
            
            if response.status_code != 200:
                raise ConfigEntryAuthFailed(ERROR_AUTH)
            
            result = response.json()
            if not result.get('success', False):
                raise ConfigEntryAuthFailed(ERROR_AUTH)
            
            self.access_token = result['result']['access_token']
            _LOGGER.debug("Successfully got access token")
            return True
            
        except Exception as err:
            _LOGGER.error("Error getting token: %s", str(err))
            raise UpdateFailed(ERROR_CONN)

    async def send_command(self, code: str, value) -> bool:
        """Send command to device."""
        try:
            if not self.access_token:
                await self._get_token()

            t = str(int(time.time() * 1000))
            path = DEVICE_COMMAND_PATH.format(device_id=self.device_id)
            
            # Låt oss testa alla kommandon - både switch och number
            commands = {
                "commands": [
                    {
                        "code": code,
                        "value": value
                    }
                ]
            }
            
            body = json.dumps(commands)
            sign = self._calculate_sign(t, path, self.access_token, "POST", body)
            
            headers = {
                'client_id': self.access_id,
                'access_token': self.access_token,
                'sign': sign,
                't': t,
                'sign_method': 'HMAC-SHA256',
                'Content-Type': 'application/json'
            }
            
            url = f"{self.api_endpoint}{path}"
            
            _LOGGER.info("Sending command: %s = %s", code, value)
            
            response = await self.hass.async_add_executor_job(
                make_api_request,
                url,
                headers,
                "POST",
                commands
            )
            
            result = response.json()
            
            if result.get('success', False):
                _LOGGER.info("✅ Command successful: %s = %s", code, value)
                await asyncio.sleep(2)
                await self.async_request_refresh()
                return True
            else:
                error_msg = result.get('msg', 'Unknown error')
                _LOGGER.error("❌ Command failed: %s = %s -> %s", code, value, error_msg)
                return False
                
        except Exception as err:
            _LOGGER.error("Error sending command %s: %s", code, str(err))
            return False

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
                    
                    # Convert to signed integer for negative temperature values
                    if value > 2147483647:  # 2^31 - 1, indicates negative value in 32-bit signed
                        value = value - 4294967296  # Convert from unsigned to signed (subtract 2^32)
                    
                    # Include all values without range restrictions
                    key = f"{property_name}_{index}"
                    decoded_values[key] = value
                        
            _LOGGER.debug(f"🔓 Decoded {property_name}: {decoded_values}")
            return decoded_values
            
        except Exception as e:
            _LOGGER.warning(f"⚠️ Failed to decode {property_name}: {e}")
            return {}

    async def _async_update_data(self):
        """Fetch data from Tuya API."""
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
            
            response = await self.hass.async_add_executor_job(
                make_api_request,
                url,
                headers
            )
            
            if response.status_code == 401:
                _LOGGER.debug("Token expired, refreshing...")
                self.access_token = None
                return await self._async_update_data()
            
            if response.status_code != 200:
                raise UpdateFailed(f"HTTP error {response.status_code}")
            
            result = response.json()
            if not result.get('success', False):
                msg = result.get('msg', '')
                if 'token' in msg.lower():
                    self.access_token = None
                    return await self._async_update_data()
                raise UpdateFailed(f"API error: {msg}")
            
            # ONLINE/OFFLINE detektering
            current_time = int(time.time() * 1000)
            properties = result.get('result', {}).get('properties', [])
            
            if properties:
                # Hitta den senaste timestamp
                latest_timestamp = max(prop.get('time', 0) for prop in properties)
                time_diff = current_time - latest_timestamp
                
                # Skanningsintervall + 1 minuts tolerans
                scan_interval_ms = self.update_interval.total_seconds() * 1000
                tolerance_ms = scan_interval_ms + (60 * 1000)  # +1 minut
                
                if time_diff > tolerance_ms:
                    self.is_online = False
                    _LOGGER.info("Device OFFLINE - data %s seconds old", time_diff // 1000)
                else:
                    self.is_online = True
                    _LOGGER.debug("Device ONLINE - fresh data (%s seconds old)", time_diff // 1000)
            else:
                self.is_online = False  # Tomma properties
                _LOGGER.info("Device OFFLINE - no properties")
            
            # Mevcut data işleme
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
            
            # Log all received properties for debugging
            pg60_decoded_keys = [k for k in data.keys() if k.startswith('pg60_') and '_' in k]
            _LOGGER.info("Received properties from Tuya API: %s total, %s pg60 decoded", 
                        len(data.keys()), len(pg60_decoded_keys))
            _LOGGER.info("Available pg60 decoded keys: %s", pg60_decoded_keys[:5])  # Show first 5
            _LOGGER.debug("Full property data: %s", data)
            
            return data
            
        except Exception as err:
            self.is_online = False
            _LOGGER.info("Device OFFLINE - exception: %s", err)
            raise UpdateFailed(f"Error: {str(err)}")
