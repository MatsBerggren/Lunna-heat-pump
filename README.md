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

Keep the local key private and do not include it in diagnostics or bug reports.

### How local PG60 telemetry works

The pump sends `pg60_status` (DP 119) asynchronously over an open local connection. The integration keeps this connection open to receive the updates, so PG60 values may take time to appear after startup or reconnection. A simple status request may not contain these values.

A live read-only test confirmed that DP 119 was received over the local network and decoded into 60 values. The test did not receive `pg60_group1`–`pg60_group4` (DPs 120–123). The existing sensor definitions use DP 119 for 52 decoded sensor mappings and DP 120 for three additional temperature sensors. The other three groups currently have no defined sensors.

All predefined entities remain registered. Sensors whose datapoints have not been received will have no current value. In particular, the three group 1 temperatures may remain unknown in local mode.

A local target-temperature change and return to the original setpoint have been verified on one Lunna heat pump. Other local control commands have not been independently verified on live hardware. Local control remains experimental and is optional, disabled by default, so local monitoring can be used without issuing control commands.

### Cloud prerequisites (only when using cloud mode)

1. Log in to the [Tuya IoT Platform](https://iot.tuya.com/).
2. Go to **Cloud > Project Management** and create a project or select an existing one.
3. In the project details, authorize the required Device Status and Device Control APIs.
4. Link your heat pump to the project.
5. Retrieve the Access ID and Access Secret from the project panel and your Device ID.

## Installation

Version 2.7.0 requires Home Assistant 2023.3 or later for its background receiver API. Local monitoring and target-temperature control were verified on Home Assistant 2026.12.3; earlier versions have not been tested end to end.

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

## Configuration

### New installation

1. Open **Settings > Devices & services** in Home Assistant.
2. Select **Add integration** and search for **Lunna Heat Pump**.
3. Choose your connection mode.
4. For **Local LAN**, enter the device name, device ID, IP address or hostname, local key and protocol version. Keep local control disabled until you are ready to verify it separately.
5. For **Cloud**, enter the Tuya IoT Platform credentials, Device ID and region.

### Migrate an existing cloud installation to Local LAN

1. Open **Settings > Devices & services > Lunna Heat Pump** and choose **Configure** to open its options.
2. Select **Local LAN** and enter the heat pump's IP address or hostname and protocol version.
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
