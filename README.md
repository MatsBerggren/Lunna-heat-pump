# Lunna Heat Pump - Home Assistant Integration

<img src="https://lunnateknik.se/assets/images/products/LT1X30/lt_1x30_1.webp?width=432&height=0&scale=1" alt="Heat Pump" width="200"/>

This integration monitors Lunna heat pumps in Home Assistant and supports both a direct local network connection and the Tuya IoT Cloud API.

## Supported models

- Lunna teknik: LT-920, LT-1230, LT-1530

The integration has only been tested with the listed brands. If your heat pump is a different brand and the integration does not work, you can run [tuya_api_test.py](test/tuya_api_test.py) and share the generated diagnostics after removing any credentials and other sensitive information.

## Choose your connection mode

| Mode | Requirements | Behavior |
| --- | --- | --- |
| Local LAN | Device ID, IP address or hostname, local key, Tuya protocol version (3.5 by default) | Direct connection to the pump; no Tuya Developer Platform subscription needed during operation. |
| Cloud | Tuya IoT Platform project, Access ID, Access Key, Device ID and region | Uses the existing Tuya Cloud API. Select this mode explicitly if you need to return to the cloud connection. |

### Local LAN prerequisites

- Home Assistant must be able to reach the heat pump over TCP port 6668. Allow this connection if the devices are on separate VLANs.
- Obtain the device ID and local key. If you already have this integration configured with a working Tuya Cloud project or trial, the local key can be retrieved during migration. The Developer Platform is not needed for subsequent local operation.
- Tuya protocol 3.5 has been verified against a Lunna heat pump using [TinyTuya](https://github.com/jasonacox/tinytuya).

Keep the local key private and do not include it in diagnostics or bug reports. The integration does not hardcode your credentials: Home Assistant stores them in the config entry's data or options, which may also be included in Home Assistant configuration backups. Protect access to your configuration storage and backups.

### How local PG60 telemetry works

The pump sends `pg60_status` (DP 119) asynchronously over an open local connection. The integration keeps this connection open to receive the updates, so PG60 values may take time to appear after startup or reconnection. A simple status request may not contain these values.

A live read-only test confirmed that DP 119 was received over the local network and decoded into 60 values. The ordinary status and refresh queries did not return the PG60 raw settings groups. A subsequent live test changed the heating target temperature and restored the original setpoint; the pump spontaneously sent `pg60_group1` (DP 120) in response.

Unlike DP 119, DP 120 represents **settings**, not live temperature measurements. Two decoded Group 1 samples match the following consecutive settings in Lunna's Modbus register documentation. The heating setpoint was additionally confirmed by the live target-temperature test; these registers have not been independently queried over Modbus.

| Group 1 index | Modbus register | Setting |
| --- | --- | --- |
| 0 | `0x1043` | Domestic hot water (DHW) set temperature |
| 1 | `0x1044` | Heating set temperature |
| 2 | `0x1045` | Cooling set temperature |
| 3 | `0x1046` | Automatic mode set temperature |
| 4 | `0x1047` | Initial buffer tank water (BTW) temperature |
| 5 | `0x1048` | Maximum BTW temperature |
| 6 | `0x1049` | DHW temperature differential |
| 7 | `0x104A` | BTW temperature differential |
| 8 | `0x104B` | Silent mode frequency |
| 9 | `0x104C` | Silent mode fan speed |
| 10 | `0x104D` | Silent mode start time |
| 11 | `0x104E` | Silent mode stop time |

The Group 1 entities display the last confirmed settings with their original update timestamp. In particular, the three existing temperature entities backed by indices 0, 3 and 5 represent the DHW, automatic mode and maximum BTW settings, respectively. The last received valid Group 1 data are cached locally and restored on restart, so an unchanged setting does not become unknown simply because the pump has not reported it again. A cached setting is not a new reading and may have changed on the pump since that last report. A fresh Local LAN installation without a cache must wait for the first authentic DP 120 report; no values are invented from other datapoints.

All predefined entities remain registered. Live telemetry still depends on receiving fresh updates. Local retrieval and the complete mappings of `pg60_group2`-`pg60_group4` (DPs 121-123) remain unverified, and these groups currently have no defined sensors. The settings register mapping above does not imply that writing PG60 blocks or accessing Modbus directly is supported.

A local target-temperature change and return to the original setpoint have been verified on one Lunna heat pump. Other local control commands have not been independently verified on live hardware. Local control remains experimental and is optional, disabled by default, so local monitoring can be used without issuing control commands.

### PG60 status interpretation and sensor names

Version 2.7.2 corrects several sensor names based on Lunna's Modbus documentation and observed local telemetry. Existing entity IDs and unique IDs are preserved so dashboards and automations continue to refer to the same entities.

| DP 119 index | Updated interpretation | Evidence and limitations |
| --- | --- | --- |
| 19, 20 | Fan 1 and Fan 2 speed (provisional) | Modbus registers `0x0011` and `0x0012` are Fan1/Fan2 speed, while `0x0013` is the only documented DC voltage. Live observations showed that index 18 remained nonzero while indices 19 and 20 dropped to zero when the compressor stopped. The fan interpretation is strongly supported, but no unit or scaling is documented. |
| 47, 48 | Zone 2 and Zone 3 temperature thresholds (provisional) | DP 119 indices 39–49 correspond structurally to the sequence of Modbus registers `0x0026`–`0x0030`. Registers `0x002E` and `0x002F` describe the zone thresholds, rather than valve positions. The correspondence and LAN scaling have not been independently verified. |

These four provisionally mapped entities expose the raw decoded numbers without a measurement unit, additional scaling or a measurement state class. They do not generate new Home Assistant long-term measurement statistics until their units and interpretation can be confirmed. Historical values and statistics are not converted or deleted by this update.

The total outlet water temperature (index 50) may report `-50` when its sensor is not installed or active. This possible sentinel has not been independently confirmed, so version 2.7.2 does not filter or rescale the value.

### Estimated energy consumption

The estimated energy consumption entity calculates energy from available AC voltage and current data over time rather than reading a measured energy meter. In Local LAN mode, the required source values may be absent, leaving the estimate unchanged. An unchanged estimate therefore does not demonstrate that the heat pump is consuming no energy. Use an independently measured energy meter for accurate energy monitoring.

### Cloud prerequisites (only when using cloud mode)

1. Log in to the [Tuya IoT Platform](https://iot.tuya.com/).
2. Go to **Cloud > Project Management** and create a project or select an existing one.
3. In the project details, authorize the required Device Status and Device Control APIs.
4. Link your heat pump to the project.
5. Retrieve the Access ID and Access Secret from the project panel and your Device ID.

## Installation

Version 2.7.5 requires Home Assistant 2023.3 or later for its background receiver API. Local monitoring and target-temperature control were verified on Home Assistant 2026.12.3; earlier versions have not been tested end to end.

An original, generic heat-pump icon is bundled with the integration. Home Assistant 2026.3 and later can display this local brand image in the integration interface; older Home Assistant versions and the legacy HACS interface may still display a placeholder. This affects the icon only, not the integration's functionality or minimum Home Assistant version.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=MatsBerggren&repository=Lunna-heat-pump&category=integration)

### Method 1: Installation via HACS (recommended)

1. Make sure HACS is installed in your Home Assistant instance.
2. Open HACS, then select **Custom repositories** from the menu.
3. Add `https://github.com/MatsBerggren/Lunna-heat-pump` and select **Integration** as the category.
4. Find and install **Lunna Heat Pump**.
5. Restart Home Assistant.

### Method 2: Manual installation

- Copy the `custom_components/lunna_heat_pump` directory from this repository into the `custom_components` directory of your Home Assistant configuration.
- Restart Home Assistant.

## Entity organization and defaults

Version 2.7.4 organizes the entities on the heat pump's Home Assistant device page around everyday monitoring. The default selection prioritizes useful values from the supported air-to-water heat pumps, without removing optional entities for other installations.

| Group | Typical entities |
| --- | --- |
| Everyday monitoring and controls | Heating setpoint, operating mode, power switch, buffer-water and inlet/outlet temperatures, outdoor temperature, compressor frequency and fault indicators. Actual controls still require the appropriate connection and control settings. |
| Configuration | Adjustable settings such as the upper/lower heating setpoint limits and sampling frequency. Mute and holiday modes are optional because local support has not been verified. |
| Diagnostics | Technical values such as compressor current, refrigerant temperatures and pressures, expansion valve, DC voltage, raw fan-speed indications, run hours and start counters. The three read-only Group1 setpoints also appear here because Home Assistant reserves the Configuration category for adjustable entities. Relevant working channels are enabled by default, but are grouped separately from the everyday sensors. |
| Optional or unverified channels | Signals for equipment or sensors that may not be installed, including ground-source and solar circuits, additional zones, and unsupported or unverified electrical/thermal energy data. These are disabled by default. |

The legacy estimated-energy entity is also disabled by default because its source data may not be available locally and the estimate is not a measured energy meter. Read-only copies of adjustable heating setpoints are disabled by default to avoid duplicate entities in the standard view. For energy monitoring, use a verified external electricity meter or independently validate the pump's electrical measurements before using them.

No existing entity IDs or unique IDs have been changed or removed. The defaults apply to newly registered entities; existing Home Assistant installations retain their entity-registry preferences. To enable or disable an optional entity, open the heat pump's device page under **Settings > Devices & services**, select the entity, and change its enabled setting in the entity's settings. Enabling an optional entity does not guarantee that the corresponding datapoint or physical sensor is available on your model.

### Show or hide additional raw property diagnostics

The **Expose all received properties** option in the integration's **Configure** screen is intended for troubleshooting and development. When enabled, it exposes additional raw property diagnostics alongside the predefined entities.

Starting with version 2.7.5, turning the option off automatically disables the additional raw diagnostics, including ones registered during a previous session, so they no longer clutter the active device view. Turning it back on restores those diagnostics that the integration disabled. Raw diagnostics you explicitly disabled yourself remain disabled.

This option does not change the predefined monitoring, configuration or diagnostic entities, and does not delete entity IDs, raw-property registry entries or historical data. Previously registered raw diagnostics can remain in the entity registry while disabled. Restoring a raw diagnostic does not guarantee a current value: only properties available from the selected connection and actually received from the pump can be displayed. In Local LAN mode, asynchronous PG60 properties may need to arrive again after a reload; the toggle does not force the pump to report a missing property or invent data.

## Configuration

### New installation

1. Open **Settings > Devices & services** in Home Assistant.
2. Select **Add integration** and search for **Lunna Heat Pump**.
3. Choose your connection mode.
4. For **Local LAN**, enter the device name, device ID, IP address or hostname, local key and protocol version. Keep local control disabled until you are ready to verify it separately.
5. For **Cloud**, enter the Tuya IoT Platform credentials, Device ID and region.

### View or change saved Local LAN settings

1. Open **Settings > Devices & services > Lunna Heat Pump** and choose **Configure**.
2. The first form shows the saved LAN address, if one has been configured. Select **Local LAN** and continue to the second form, **Local Network Settings**.
3. Here you can edit the heat pump's IP address or hostname, Tuya protocol version and optional local control setting.
4. The local key is not displayed. Leave the masked key field blank to keep the previously saved key, or enter a new key if it needs to be replaced.
5. Save the settings. An existing Local LAN connection applies changed settings when the config entry reloads; the entity IDs remain unchanged.

### Migrate an existing cloud installation to Local LAN

1. Open **Settings > Devices & services > Lunna Heat Pump** and choose **Configure** to open its options.
2. Select **Local LAN** and continue to the second form. Enter the heat pump's IP address or hostname and protocol version.
3. Enter the local key, or leave it empty to allow retrieval through the existing working cloud configuration while your trial or API access is still active.
4. Keep local control disabled for the initial verification and save the options. Existing device and predefined entity IDs are retained when migrating the same installation.
5. Allow time for the pump to send its first PG60 status update and verify that the expected readings are present.

You can explicitly select **Cloud** again in the options if necessary, provided the existing cloud credentials remain valid.

## Support My Work

If you find this integration helpful, consider supporting the development:

[![Become a Patreon](https://img.shields.io/badge/Become_a-Patron-red.svg?style=for-the-badge&logo=patreon)](https://www.patreon.com/MatsBerggren)

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Disclaimer

This integration is an independent project and is not affiliated with, endorsed by, or connected to Tuya Inc. in any way. It is provided "as is" without warranty of any kind. Use at your own risk.
