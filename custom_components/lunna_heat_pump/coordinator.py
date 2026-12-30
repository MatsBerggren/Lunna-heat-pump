"""DataUpdateCoordinator for Tuya Heatpump."""
from __future__ import annotations
import logging
import time
import hmac
import hashlib
import requests
import json
import asyncio
import base64
import binascii
import struct
from datetime import datetime, timedelta, timezone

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
    CONF_CONNECTION_MODE,
    CONNECTION_CLOUD,
    CONNECTION_LOCAL,
    CONF_HOST,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    CONF_DEVICE_NAME,
    CONF_ENABLE_LOCAL_CONTROL,
    DEFAULT_PROTOCOL_VERSION,
    ERROR_AUTH,
    ERROR_CONN,
    DEFAULT_NAME,
    DEFAULT_MANUFACTURER,
    DEFAULT_MODEL,
    DEFAULT_ICON,
)
from .local_client import DP_TO_CODE, LocalTuyaClient, LocalTuyaError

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

        def configured(key, default=None):
            return config_entry.options.get(key, config_entry.data.get(key, default))

        self.connection_mode = configured(CONF_CONNECTION_MODE, CONNECTION_CLOUD)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            # Local mode schedules its own periodic status reads; otherwise
            # frequent push updates can indefinitely postpone the next poll.
            update_interval=None if self.connection_mode == CONNECTION_LOCAL else scan_interval,
        )
        self.access_id = config_entry.data.get(CONF_ACCESS_ID)
        self.access_key = config_entry.data.get(CONF_ACCESS_KEY)
        self.device_id = config_entry.data[CONF_DEVICE_ID]
        self.region = config_entry.data.get(CONF_REGION)
        self.api_endpoint = REGIONS.get(self.region)
        self.access_token = None
        self.device_name = DEFAULT_NAME  # Standardvärde
        self.is_online = True  # Online-status - anta online från början
        
        _LOGGER.info("🌍 Region: %s, API endpoint: %s", self.region, self.api_endpoint)
        _LOGGER.info("🔑 Device ID: %s", self.device_id)

        # Enhetsinfo - tillfälligt
        self.device_name = configured(CONF_DEVICE_NAME, self.device_name)
        self.local_host = configured(CONF_HOST)
        self.local_key = configured(CONF_LOCAL_KEY)
        self.local_protocol = float(configured(CONF_PROTOCOL_VERSION, DEFAULT_PROTOCOL_VERSION))
        self.local_controls_enabled = configured(CONF_ENABLE_LOCAL_CONTROL, False)
        self._local_client = None
        self._local_lock = asyncio.Lock()
        self._local_stop = asyncio.Event()
        self._local_task = None
        self._local_data = {}
        self._last_pg60_status = None
        # Group1 is a configuration block, not live telemetry. Keep only the
        # last valid LAN report, with its original receipt timestamp.
        self._group1_record = None
        self._group1_saved_record = None
        self._group1_storage_lock = asyncio.Lock()
        self._group1_storage_loaded = False
        self._group1_save_retry_at = 0.0
        self._group1_store = None
        entry_id = getattr(config_entry, "entry_id", None)
        if (
            self.connection_mode == CONNECTION_LOCAL
            and isinstance(entry_id, str)
            and entry_id
        ):
            # Config-flow validation creates a temporary entry without an ID;
            # it must never read or write another entry's saved parameters.
            from homeassistant.helpers.storage import Store

            self._group1_store = Store(
                hass, 1, f"{DOMAIN}.{entry_id}.pg60_group1",
                private=True, atomic_writes=True,
            )
        self._local_poll_interval = scan_interval.total_seconds()
        self._pg60_stale_seconds = max(180, 2 * scan_interval.total_seconds())
        _LOGGER.info("Using %s connection", self.connection_mode)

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
        if self.connection_mode == CONNECTION_LOCAL:
            # Keep the existing entity unique IDs (derived from the device name).
            return {"name": self.device_name, "product_name": DEFAULT_MODEL}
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
        if self.connection_mode == CONNECTION_LOCAL:
            if not self.local_controls_enabled:
                _LOGGER.warning("Local control is disabled; enable it in integration options")
                return False
            try:
                result = await self._async_local_call("set_value", code, value)
                if result:
                    await self._async_merge_local_dps(result)
                    self.async_set_updated_data(dict(self._local_data))
                await self.async_request_refresh()
                return True
            except LocalTuyaError as err:
                _LOGGER.warning("Local command %s failed: %s", code, err)
                return False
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

    async def _async_local_call(self, method, *args):
        """Serialize TinyTuya socket operations and keep them off the event loop."""
        async with self._local_lock:
            if self._local_stop.is_set():
                raise LocalTuyaError("Local connection is closing")
            if self._local_client is None:
                self._local_client = await self.hass.async_add_executor_job(
                    LocalTuyaClient,
                    self.device_id,
                    self.local_host,
                    self.local_key,
                    self.local_protocol,
                )
            operation = getattr(self._local_client, method)
            return await self.hass.async_add_executor_job(operation, *args)

    @staticmethod
    def _decode_group1(raw):
        """Strictly validate the original base64 parameter block."""
        # 12 documented 32-bit words minimum; 60 is the protocol maximum
        # used by this integration (a historical Group1 report had 57).
        if not isinstance(raw, str) or not 64 <= len(raw) <= 320:
            return None
        try:
            decoded = base64.b64decode(raw, validate=True)
        except (ValueError, binascii.Error):
            return None
        if not 48 <= len(decoded) <= 240 or len(decoded) % 4:
            return None
        return {
            f"pg60_group1_{index}": value[0]
            for index, value in enumerate(struct.iter_unpack(">i", decoded))
        }

    @staticmethod
    def _valid_group1_timestamp(timestamp):
        """Check a stored receipt timestamp without fabricating a new time."""
        return (
            type(timestamp) is int
            and 0 < timestamp <= int(time.time() * 1000) + 300_000
        )

    def _apply_group1_record(self, record, *, cached):
        """Expose a valid Group1 report, preserving receipt metadata."""
        decoded = self._decode_group1(record["raw"])
        if decoded is None:
            return
        timestamp = record["received_at_ms"]
        last_update = datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S')
        received_at = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc).isoformat()
        meta = {
            "timestamp": timestamp,
            "last_update": last_update,
            "received_at": received_at,
            "cached": cached,
        }
        for existing in tuple(self._local_data):
            if existing == "pg60_group1" or existing.startswith("pg60_group1_"):
                del self._local_data[existing]
        self._local_data["pg60_group1"] = {
            "value": record["raw"], "type": "raw", **meta,
        }
        for key, value in decoded.items():
            self._local_data[key] = {
                "value": value, "type": "decoded_temperature", **meta,
            }

    async def _async_restore_group1(self):
        """Load persisted parameters once, never replacing a live report."""
        if self._group1_store is None or self._group1_storage_loaded:
            return
        async with self._group1_storage_lock:
            if self._group1_storage_loaded:
                return
            try:
                record = await self._group1_store.async_load()
            except Exception:
                _LOGGER.warning("Could not load the saved local PG60 Group1 report")
                record = None
            self._group1_storage_loaded = True
            # A local command or receive may have obtained fresh Group1 while
            # the storage load was in flight. That value always wins.
            if self._group1_record is not None or record is None:
                return
            if (
                not isinstance(record, dict)
                or record.get("device_id") != self.device_id
                or not self._valid_group1_timestamp(record.get("received_at_ms"))
                or self._decode_group1(record.get("raw")) is None
            ):
                _LOGGER.warning("Ignoring an invalid or mismatched saved PG60 Group1 report")
                return
            # Retain exactly the supported fields, not arbitrary stored data.
            self._group1_record = self._group1_saved_record = {
                "device_id": record["device_id"],
                "raw": record["raw"],
                "received_at_ms": record["received_at_ms"],
            }
            self._apply_group1_record(self._group1_record, cached=True)

    async def _async_save_group1(self, *, force=False):
        """Commit a genuine LAN report immediately using HA's async Store."""
        if self._group1_store is None:
            return
        async with self._group1_storage_lock:
            record = self._group1_record
            if record is None or record is self._group1_saved_record:
                return
            if not force and time.monotonic() < self._group1_save_retry_at:
                return
            try:
                # The record is replaced, never mutated, as new reports arrive.
                await self._group1_store.async_save(record)
            except Exception:
                # Keep the valid in-memory report; retry later without failing
                # the heat-pump connection or disclosing the stored payload.
                self._group1_save_retry_at = time.monotonic() + 60
                _LOGGER.warning("Could not save the local PG60 Group1 report")
                return
            self._group1_saved_record = record
            self._group1_save_retry_at = 0.0

    async def _async_merge_local_dps(self, dps):
        """Merge received datapoints and persist the newest valid Group1."""
        self._merge_local_dps(dps)
        await self._async_save_group1()

    def _merge_local_dps(self, dps):
        """Merge a partial local report into the existing cloud-shaped data."""
        timestamp = int(time.time() * 1000)
        last_update = datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S')
        for dp_id, value in dps.items():
            code = DP_TO_CODE.get(str(dp_id))
            if code is None:
                continue
            if code == "pg60_group1":
                if self._decode_group1(value) is not None:
                    self._group1_record = {
                        "device_id": self.device_id,
                        "raw": value,
                        "received_at_ms": timestamp,
                    }
                    self._apply_group1_record(self._group1_record, cached=False)
                else:
                    # Do not let a corrupt report overwrite a genuine one or
                    # give old values a new timestamp.
                    if self._group1_record is not None:
                        self._apply_group1_record(self._group1_record, cached=True)
                    _LOGGER.warning("Ignoring an invalid local PG60 Group1 report")
                continue
            if code.startswith("pg60_"):
                value_type = "raw"
            elif isinstance(value, bool):
                value_type = "bool"
            elif isinstance(value, int):
                value_type = "value"
            else:
                value_type = "enum"
            self._local_data[code] = {
                "value": value, "timestamp": timestamp,
                "type": value_type, "last_update": last_update,
            }
            if code.startswith("pg60_"):
                # An invalid replacement must not leave the old decoded values
                # looking current.
                for existing in tuple(self._local_data):
                    if existing.startswith(f"{code}_"):
                        del self._local_data[existing]
                if isinstance(value, str):
                    decoded = self._decode_pg60_data(value, code)
                    for decoded_key, decoded_value in decoded.items():
                        self._local_data[decoded_key] = {
                            "value": decoded_value, "timestamp": timestamp,
                            "type": "decoded_temperature", "last_update": last_update,
                        }
                    if code == "pg60_status" and decoded:
                        self._last_pg60_status = time.monotonic()

    def _expire_stale_pg60(self):
        """Do not present unchanged telemetry indefinitely if pushes stop."""
        if self._last_pg60_status is None or (
            time.monotonic() - self._last_pg60_status <= self._pg60_stale_seconds
        ):
            return False
        for key in tuple(self._local_data):
            if key == "pg60_status" or key.startswith("pg60_status_"):
                del self._local_data[key]
        self._last_pg60_status = None
        _LOGGER.warning("No recent PG60 status report; telemetry is unknown until a new report arrives")
        return True

    async def _async_local_disconnect(self):
        """Discard stale telemetry but keep last confirmed Group1 parameters."""
        async with self._local_lock:
            client, self._local_client = self._local_client, None
            if client is not None:
                await self.hass.async_add_executor_job(client.close)
        self._local_data.clear()
        if self._group1_record is not None:
            self._apply_group1_record(self._group1_record, cached=True)
        self._last_pg60_status = None
        self.is_online = False

    async def _async_local_status(self):
        """Read ordinary datapoints without discarding earlier PG60 pushes."""
        await self._async_restore_group1()
        dps = await self._async_local_call("status")
        await self._async_merge_local_dps(dps)
        self._expire_stale_pg60()
        self.is_online = True
        return dict(self._local_data)

    async def _async_listen_local(self):
        """Receive spontaneous reports and keep the Tuya session alive."""
        last_heartbeat = time.monotonic()
        last_status = last_heartbeat
        retry_delay = 1
        while not self._local_stop.is_set():
            try:
                if self._local_client is None:
                    self.async_set_updated_data(await self._async_local_status())
                    last_heartbeat = time.monotonic()
                    last_status = last_heartbeat
                if time.monotonic() - last_status >= self._local_poll_interval:
                    self.async_set_updated_data(await self._async_local_status())
                    last_status = time.monotonic()
                    last_heartbeat = last_status
                if time.monotonic() - last_heartbeat >= 12:
                    dps = await self._async_local_call("heartbeat")
                    last_heartbeat = time.monotonic()
                else:
                    dps = await self._async_local_call("receive")
                # Finish persisting a report already received from the LAN
                # even if unload started while the socket read was pending.
                if dps:
                    await self._async_merge_local_dps(dps)
                if self._local_stop.is_set():
                    break
                if dps:
                    self.is_online = True
                expired = self._expire_stale_pg60()
                if dps or expired:
                    self.async_set_updated_data(dict(self._local_data))
                retry_delay = 1
            except Exception as err:
                if self._local_stop.is_set():
                    break
                await self._async_local_disconnect()
                # Never expose a third-party exception, which may contain
                # private device data, when reporting a connection failure.
                reason = str(err) if isinstance(err, LocalTuyaError) else "Unexpected local receiver error"
                self.async_set_update_error(UpdateFailed(reason))
                try:
                    await asyncio.wait_for(self._local_stop.wait(), timeout=retry_delay)
                except asyncio.TimeoutError:
                    pass
                retry_delay = min(30, retry_delay * 2)

    def async_start_local_listener(self):
        """Start the background reader once the entry is set up."""
        if self.connection_mode == CONNECTION_LOCAL and self._local_task is None:
            self._local_task = self.hass.async_create_background_task(
                self._async_listen_local(), f"{DOMAIN} local receiver"
            )

    async def async_close(self):
        """Stop the listener before releasing the socket (also used by validation)."""
        self._local_stop.set()
        try:
            if self._local_task is not None:
                await self._local_task
        except asyncio.CancelledError:
            if self._local_task is None or not self._local_task.cancelled():
                raise
        finally:
            self._local_task = None
            try:
                if self._local_client is not None:
                    await self._async_local_disconnect()
            finally:
                await self._async_save_group1(force=True)

    async def _async_update_data(self):
        """Fetch data using the configured connection."""
        if self.connection_mode == CONNECTION_LOCAL:
            try:
                return await self._async_local_status()
            except LocalTuyaError as err:
                await self._async_local_disconnect()
                raise UpdateFailed(str(err)) from err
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
