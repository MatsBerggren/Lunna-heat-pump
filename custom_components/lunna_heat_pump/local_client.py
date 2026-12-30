"""Synchronous Tuya LAN transport for the Lunna heat pump.

TinyTuya calls must be serialized by the caller, including reads, heartbeats,
commands, and closing the socket. PG60 reports are pushed on a persistent
connection and may not be included in the response to a status request.
"""

from __future__ import annotations

from typing import Any

import tinytuya


# Product cspfxo9nw3raqvme. The PG60 datapoint IDs map to the same property
# names returned by the existing cloud API.
DP_TO_CODE: dict[str, str] = {
    "1": "switch",
    "2": "mode",
    "15": "fault",
    "101": "sample_fre_set",
    "102": "heat_settemp",
    "103": "eco_mode",
    "104": "units_state",
    "105": "eco_timer",
    "115": "heat_settempup",
    "116": "heat_settemplow",
    "119": "pg60_status",
    "120": "pg60_group1",
    "121": "pg60_group2",
    "122": "pg60_group3",
    "123": "pg60_group4",
    "199": "extra_fault",
}
CODE_TO_DP: dict[str, str] = {code: dp for dp, code in DP_TO_CODE.items()}

# Limit writes to controls already defined by the integration. In particular,
# do not send commands to raw PG60 blocks, even when the cloud model labels
# them writable, or to fault datapoints.
LOCAL_WRITE_CODES = frozenset(
    {
        "switch",
        "mode",
        "sample_fre_set",
        "heat_settemp",
        "heat_settempup",
        "heat_settemplow",
    }
)
_MODE_VALUES = frozenset(
    {
        "heat",
        "cool",
        "auto",
        "hot_water",
        "cool_hot_water",
        "heat_hot_water",
        "auto_dhw",
    }
)
_SAMPLE_FREQUENCY_VALUES = frozenset({"0", "1", "2", "3"})
_TEMPERATURE_RANGES = {
    "heat_settemp": (10, 60),
    "heat_settempup": (10, 80),
    "heat_settemplow": (0, 60),
}

# Keep messages independent of TinyTuya's payload or device representation:
# these may contain the local encryption key or private device data.
_ERROR_MESSAGES = {
    900: "invalid response",
    901: "network connection failed",
    902: "response timed out",
    903: "value out of range",
    904: "unexpected response",
    905: "device unreachable",
    906: "device state unknown",
    907: "function not supported",
    908: "unexpected device type",
    912: "invalid parameters",
    914: "incorrect local key or protocol version",
}


class LocalTuyaError(RuntimeError):
    """A local connection or command failed."""


class LocalTuyaClient:
    """Keep a single TinyTuya 1.21.1 connection open for reads and pushes."""

    def __init__(
        self,
        device_id: str,
        host: str,
        local_key: str,
        protocol_version: float = 3.5,
    ) -> None:
        if not isinstance(device_id, str) or not device_id.strip():
            raise LocalTuyaError("A device ID is required")
        if not isinstance(host, str) or not host.strip():
            raise LocalTuyaError("A local host is required")
        if not isinstance(local_key, str) or len(local_key.encode("utf-8")) != 16:
            raise LocalTuyaError("A 16-byte local key is required")
        try:
            version = float(protocol_version)
        except (TypeError, ValueError):
            raise LocalTuyaError("Invalid Tuya protocol version") from None
        if version not in (3.1, 3.2, 3.3, 3.4, 3.5):
            raise LocalTuyaError("Unsupported Tuya protocol version")

        try:
            self._device = tinytuya.Device(
                device_id.strip(),
                host.strip(),
                local_key,
                version=version,
                persist=True,
                connection_timeout=4,
                connection_retry_limit=1,
                connection_retry_delay=0.5,
                # Do not automatically resend a command if its response is
                # lost. The heat pump may already have applied the command.
                send_retry_limit=0,
            )
        except Exception:
            raise LocalTuyaError("Could not initialize the local client") from None

    @staticmethod
    def _dps(response: Any, operation: str) -> dict[str, Any]:
        """Extract received datapoints, rejecting errors without logging payloads."""
        if response is None:
            return {}
        if not isinstance(response, dict):
            raise LocalTuyaError(f"Local {operation}: invalid response")
        if "Err" in response or "Error" in response:
            try:
                error = int(response.get("Err"))
            except (TypeError, ValueError):
                error = -1
            description = _ERROR_MESSAGES.get(error, "device reported an error")
            raise LocalTuyaError(f"Local {operation}: {description}")
        dps = response.get("dps")
        if dps is None:
            return {}
        if not isinstance(dps, dict):
            raise LocalTuyaError(f"Local {operation}: invalid datapoints")
        # Standardize numeric identifiers. Keep unmapped datapoints for the
        # caller to handle, rather than silently discarding future additions.
        return {str(dp): value for dp, value in dps.items() if str(dp).isdigit()}

    def _check_retcode(self, operation: str) -> int | None:
        """Reject nonzero response codes when TinyTuya matched a reply."""
        retcode = getattr(self._device, "cmd_retcode", None)
        if retcode is None:
            return None
        try:
            retcode = int(retcode)
        except (ValueError, TypeError):
            raise LocalTuyaError(f"Local {operation}: invalid return code") from None
        if retcode != 0:
            raise LocalTuyaError(f"Local {operation}: device rejected the request")
        return retcode

    def status(self) -> dict[str, Any]:
        """Query device status; pushed datapoints may arrive in the same read."""
        try:
            response = self._device.status()
        except Exception:
            raise LocalTuyaError("Local status request failed") from None
        self._check_retcode("status")
        dps = self._dps(response, "status")
        if not dps:
            raise LocalTuyaError("Local status: no datapoints received")
        return dps

    def receive(self) -> dict[str, Any]:
        """Read a spontaneous report; an ordinary idle timeout is not an error."""
        try:
            response = self._device.receive()
        except TimeoutError:
            return {}
        except Exception:
            raise LocalTuyaError("Local receive failed") from None
        return self._dps(response, "receive")

    def heartbeat(self) -> dict[str, Any]:
        """Keep the persistent connection alive and collect any received report."""
        try:
            response = self._device.heartbeat(nowait=False)
        except Exception:
            raise LocalTuyaError("Local heartbeat failed") from None
        self._check_retcode("heartbeat")
        return self._dps(response, "heartbeat")

    @staticmethod
    def _validate_command(code: str, value: Any) -> None:
        if code not in LOCAL_WRITE_CODES:
            raise LocalTuyaError("This datapoint is not supported for local writes")
        if code == "switch":
            valid = isinstance(value, bool)
        elif code == "mode":
            valid = isinstance(value, str) and value in _MODE_VALUES
        elif code == "sample_fre_set":
            valid = isinstance(value, str) and value in _SAMPLE_FREQUENCY_VALUES
        else:
            low, high = _TEMPERATURE_RANGES[code]
            valid = type(value) is int and low <= value <= high
        if not valid:
            raise LocalTuyaError("The local command value is invalid")

    def set_value(self, code: str, value: Any) -> dict[str, Any]:
        """Send a supported command, returning only datapoints actually received.

        An empty acknowledgement is accepted only if it has a successful
        return code. If an unrelated push arrived instead of the acknowledgement,
        perform a single readback rather than assuming success or repeating the
        write. No optimistic state is synthesized from the requested value.
        """
        self._validate_command(code, value)
        dp = CODE_TO_DP[code]
        try:
            response = self._device.set_value(dp, value, nowait=False)
        except Exception:
            raise LocalTuyaError("Local command failed") from None
        retcode = self._check_retcode("command")
        dps = self._dps(response, "command")
        if retcode == 0 or (dp in dps and dps[dp] == value):
            return dps
        dps.update(self.status())
        if dp not in dps or dps[dp] != value:
            raise LocalTuyaError("Local command could not be confirmed")
        return dps

    def close(self) -> None:
        """Release the socket without exposing errors or device credentials."""
        try:
            self._device.close()
        except Exception:
            pass
