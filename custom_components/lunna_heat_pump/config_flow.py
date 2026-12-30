"""Configuration flows for the Lunna Heat Pump integration."""
from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import device_registry as dr, selector

from .const import (
    CONF_ACCESS_ID,
    CONF_ACCESS_KEY,
    CONF_CONNECTION_MODE,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_ENABLE_LOCAL_CONTROL,
    CONF_HOST,
    CONF_INCLUDE_ALL_PROPERTIES,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    CONF_REGION,
    CONF_SCAN_INTERVAL,
    CONNECTION_CLOUD,
    CONNECTION_LOCAL,
    DEFAULT_INCLUDE_ALL_PROPERTIES,
    DEFAULT_NAME,
    DEFAULT_PROTOCOL_VERSION,
    DEFAULT_REGION,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    REGIONS,
)
from .coordinator import TuyaScaleDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)
_PROTOCOL_VERSIONS = ("3.1", "3.2", "3.3", "3.4", "3.5")


def _connection_selector(choices: list[str]) -> selector.SelectSelector:
    """Use translatable labels for the two connection modes."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=choices,
            mode=selector.SelectSelectorMode.DROPDOWN,
            translation_key="connection_mode",
        )
    )


def _protocol_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=list(_PROTOCOL_VERSIONS),
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _password_selector() -> selector.TextSelector:
    return selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
    )


def _common_fields(
    scan_interval: int = DEFAULT_SCAN_INTERVAL,
    include_all: bool = DEFAULT_INCLUDE_ALL_PROPERTIES,
) -> dict:
    return {
        vol.Optional(CONF_SCAN_INTERVAL, default=scan_interval): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1,
                max=60,
                step=1,
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
        vol.Optional(CONF_INCLUDE_ALL_PROPERTIES, default=include_all): (
            selector.BooleanSelector()
        ),
    }


STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CONNECTION_MODE, default=CONNECTION_LOCAL): (
            _connection_selector([CONNECTION_CLOUD, CONNECTION_LOCAL])
        ),
    }
)

STEP_CLOUD_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_ACCESS_ID): vol.All(str, vol.Length(min=1)),
        vol.Required(CONF_ACCESS_KEY): _password_selector(),
        vol.Required(CONF_DEVICE_ID): vol.All(str, vol.Length(min=1)),
        vol.Required(CONF_REGION, default=DEFAULT_REGION): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=list(REGIONS),
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        **_common_fields(),
    }
)

STEP_LOCAL_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): vol.All(str, vol.Length(min=1)),
        vol.Required(CONF_DEVICE_ID): vol.All(str, vol.Length(min=1)),
        vol.Required(CONF_LOCAL_KEY): _password_selector(),
        vol.Required(CONF_DEVICE_NAME, default=DEFAULT_NAME): (
            vol.All(str, vol.Length(min=1))
        ),
        vol.Required(CONF_PROTOCOL_VERSION, default=str(DEFAULT_PROTOCOL_VERSION)): (
            _protocol_selector()
        ),
        vol.Optional(CONF_ENABLE_LOCAL_CONTROL, default=False): selector.BooleanSelector(),
        **_common_fields(),
    }
)


class CannotConnect(HomeAssistantError):
    """The selected transport could not connect to the heat pump."""


class InvalidAuth(HomeAssistantError):
    """The chosen connection credentials were rejected."""


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, str]:
    """Validate the requested transport without retaining an open connection."""
    mock_config = SimpleNamespace(data=data, options={})
    coordinator = None
    try:
        coordinator = TuyaScaleDataUpdateCoordinator(hass, mock_config)
        await coordinator.async_refresh()
        # DataUpdateCoordinator can record a refresh failure without raising it.
        if not coordinator.last_update_success:
            raise CannotConnect
    except ConfigEntryAuthFailed as err:
        raise InvalidAuth from err
    except (CannotConnect, InvalidAuth):
        raise
    except Exception as err:
        # Do not log exceptions or form data that could contain credentials.
        _LOGGER.debug("Connection validation failed (%s)", type(err).__name__)
        raise CannotConnect from err
    finally:
        if coordinator is not None:
            try:
                await coordinator.async_close()
            except Exception:
                _LOGGER.warning("Could not close the temporary connection")

    return {"title": f"Lunna Heat Pump ({data[CONF_DEVICE_ID]})"}


def _normalize_local(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize local form fields without modifying the local key."""
    return {
        **data,
        CONF_CONNECTION_MODE: CONNECTION_LOCAL,
        CONF_HOST: data[CONF_HOST].strip(),
        CONF_PROTOCOL_VERSION: float(data[CONF_PROTOCOL_VERSION]),
    }


class TuyaScaleOptionsFlow(config_entries.OptionsFlow):
    """Configure refresh options and migrate an existing entry to local mode."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
        self._pending_options: dict[str, Any] | None = None

    def _stored(self, key: str, default: Any = None) -> Any:
        """Use options before the original entry data."""
        return self._entry.options.get(key, self._entry.data.get(key, default))

    def _has_cloud_credentials(self) -> bool:
        return all(self._stored(key) for key in (CONF_ACCESS_ID, CONF_ACCESS_KEY, CONF_REGION))

    def _loaded_coordinator(self) -> TuyaScaleDataUpdateCoordinator | None:
        return self.hass.data.get(DOMAIN, {}).get(self._entry.entry_id)

    def _device_name(self, coordinator: TuyaScaleDataUpdateCoordinator | None) -> str:
        """Preserve the device name used in legacy entity unique IDs."""
        if coordinator is not None and coordinator.device_name:
            return coordinator.device_name
        if stored_name := self._stored(CONF_DEVICE_NAME):
            return stored_name
        device = dr.async_get(self.hass).async_get_device(
            identifiers={(DOMAIN, self._stored(CONF_DEVICE_ID))}
        )
        if device is not None and device.name:
            return device.name
        return DEFAULT_NAME

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select the connection mode and update common options."""
        errors: dict[str, str] = {}
        current_mode = self._stored(CONF_CONNECTION_MODE, CONNECTION_CLOUD)
        choices = [CONNECTION_LOCAL]
        if self._has_cloud_credentials():
            choices.insert(0, CONNECTION_CLOUD)
        default_mode = current_mode if current_mode in choices else CONNECTION_LOCAL

        if user_input is not None:
            mode = user_input[CONF_CONNECTION_MODE]
            if mode not in choices:
                errors[CONF_CONNECTION_MODE] = "cloud_credentials_required"
            else:
                # Preserve the LAN settings when switching temporarily back to cloud.
                options = {**self._entry.options, **user_input}
                if mode == CONNECTION_LOCAL:
                    self._pending_options = options
                    return await self.async_step_local()
                if current_mode != CONNECTION_CLOUD:
                    try:
                        await validate_input(self.hass, {**self._entry.data, **options})
                    except InvalidAuth:
                        errors["base"] = "invalid_auth"
                    except CannotConnect:
                        errors["base"] = "cannot_connect"
                    else:
                        return self.async_create_entry(title="", data=options)
                else:
                    return self.async_create_entry(title="", data=options)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CONNECTION_MODE, default=default_mode): (
                        _connection_selector(choices)
                    ),
                    **_common_fields(
                        self._stored(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                        self._stored(
                            CONF_INCLUDE_ALL_PROPERTIES, DEFAULT_INCLUDE_ALL_PROPERTIES
                        ),
                    ),
                }
            ),
            description_placeholders={"lan_host": self._stored(CONF_HOST) or "—"},
            errors=errors,
        )

    async def async_step_local(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose LAN settings without recreating the existing config entry."""
        if self._pending_options is None:
            return await self.async_step_init()

        errors: dict[str, str] = {}
        submitted = user_input or {}
        if user_input is not None:
            settings = _normalize_local(user_input)
            coordinator = self._loaded_coordinator()
            current_mode = self._stored(CONF_CONNECTION_MODE, CONNECTION_CLOUD)
            local_key = settings.get(CONF_LOCAL_KEY) or self._stored(CONF_LOCAL_KEY)
            if not local_key and current_mode == CONNECTION_CLOUD and coordinator is not None:
                try:
                    info = await coordinator.get_device_info()
                    local_key = info.get("local_key") if info else None
                except Exception:
                    # No credentials or response body in logs.
                    _LOGGER.debug("Cloud-assisted local key retrieval failed")
            if not settings[CONF_HOST]:
                errors[CONF_HOST] = "host_required"
            if not local_key:
                errors[CONF_LOCAL_KEY] = "local_key_required"
            elif len(local_key.encode("utf-8")) != 16:
                errors[CONF_LOCAL_KEY] = "invalid_local_key"

            if not errors:
                options = {
                    **self._pending_options,
                    **settings,
                    CONF_LOCAL_KEY: local_key,
                    CONF_DEVICE_NAME: self._device_name(coordinator),
                }
                # Many Tuya devices only permit one LAN connection. Do not open
                # a second one while a loaded local coordinator owns the socket.
                # Changes to its LAN settings are applied when the entry reloads.
                if current_mode == CONNECTION_LOCAL and coordinator is not None:
                    return self.async_create_entry(title="", data=options)
                try:
                    await validate_input(self.hass, {**self._entry.data, **options})
                except InvalidAuth:
                    errors["base"] = "invalid_auth"
                except CannotConnect:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(title="", data=options)

        return self.async_show_form(
            step_id="local",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_HOST,
                        default=submitted.get(CONF_HOST, self._stored(CONF_HOST, "")),
                    ): vol.All(str, vol.Length(min=1)),
                    # Deliberately omit the stored value from the password field.
                    vol.Optional(CONF_LOCAL_KEY): _password_selector(),
                    vol.Required(
                        CONF_PROTOCOL_VERSION,
                        default=str(
                            submitted.get(
                                CONF_PROTOCOL_VERSION,
                                self._stored(CONF_PROTOCOL_VERSION, DEFAULT_PROTOCOL_VERSION),
                            )
                        ),
                    ): _protocol_selector(),
                    vol.Optional(
                        CONF_ENABLE_LOCAL_CONTROL,
                        default=submitted.get(
                            CONF_ENABLE_LOCAL_CONTROL,
                            self._stored(CONF_ENABLE_LOCAL_CONTROL, False),
                        ),
                    ): selector.BooleanSelector(),
                }
            ),
            errors=errors,
        )


class TuyaScaleConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure a heat pump using the cloud API or the local network."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            if user_input[CONF_CONNECTION_MODE] == CONNECTION_LOCAL:
                return await self.async_step_local()
            return await self.async_step_cloud()
        return self.async_show_form(step_id="user", data_schema=STEP_USER_DATA_SCHEMA)

    async def async_step_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is None:
            return self.async_show_form(step_id="cloud", data_schema=STEP_CLOUD_DATA_SCHEMA)
        data = {
            **user_input,
            CONF_DEVICE_ID: user_input[CONF_DEVICE_ID].strip(),
            CONF_CONNECTION_MODE: CONNECTION_CLOUD,
        }
        errors = await self._validate_new(data)
        if errors:
            return self.async_show_form(
                step_id="cloud", data_schema=STEP_CLOUD_DATA_SCHEMA, errors=errors
            )
        return self._create_device_entry(data)

    async def async_step_local(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is None:
            return self.async_show_form(step_id="local", data_schema=STEP_LOCAL_DATA_SCHEMA)
        data = _normalize_local(user_input)
        data[CONF_DEVICE_ID] = data[CONF_DEVICE_ID].strip()
        data[CONF_DEVICE_NAME] = data[CONF_DEVICE_NAME].strip()
        errors = {}
        if not data[CONF_HOST]:
            errors[CONF_HOST] = "host_required"
        if not data[CONF_DEVICE_NAME]:
            errors[CONF_DEVICE_NAME] = "name_required"
        if len(data[CONF_LOCAL_KEY].encode("utf-8")) != 16:
            errors[CONF_LOCAL_KEY] = "invalid_local_key"
        if not errors:
            errors = await self._validate_new(data)
        if errors:
            return self.async_show_form(
                step_id="local", data_schema=STEP_LOCAL_DATA_SCHEMA, errors=errors
            )
        return self._create_device_entry(data)

    async def _validate_new(self, data: dict[str, Any]) -> dict[str, str]:
        if not data[CONF_DEVICE_ID]:
            return {CONF_DEVICE_ID: "device_id_required"}
        # Reject duplicate entries before contacting a device with a possibly
        # already-open LAN socket.
        await self.async_set_unique_id(data[CONF_DEVICE_ID])
        self._abort_if_unique_id_configured()
        try:
            await validate_input(self.hass, data)
        except CannotConnect:
            return {"base": "cannot_connect"}
        except InvalidAuth:
            return {"base": "invalid_auth"}
        except Exception as err:
            _LOGGER.debug("Unexpected validation error (%s)", type(err).__name__)
            return {"base": "unknown"}
        return {}

    def _create_device_entry(self, data: dict[str, Any]) -> FlowResult:
        """Create the config entry while keeping options in their usual bucket."""
        options = {
            key: data.pop(key)
            for key in (CONF_SCAN_INTERVAL, CONF_INCLUDE_ALL_PROPERTIES)
            if key in data
        }
        return self.async_create_entry(
            title=f"Lunna Heat Pump ({data[CONF_DEVICE_ID]})",
            data=data,
            options=options,
        )

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        return TuyaScaleOptionsFlow(config_entry)
