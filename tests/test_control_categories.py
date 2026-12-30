"""Check entity categories and registration defaults without contacting a pump."""

from types import SimpleNamespace

import pytest

pytest.importorskip("homeassistant")
pytest.importorskip("tinytuya")

from homeassistant.helpers.entity import EntityCategory

from custom_components.lunna_heat_pump.binary_sensor import (
    TuyaHeatpumpBinarySensor,
    TuyaHeatpumpOnlineSensor,
)
from custom_components.lunna_heat_pump.const import PRIMARY_SENSOR_TYPES, SENSOR_TYPES
from custom_components.lunna_heat_pump.number import TuyaHeatpumpNumber
from custom_components.lunna_heat_pump.select import TuyaHeatpumpSelect
from custom_components.lunna_heat_pump.sensor import (
    TuyaEnergySensor,
    TuyaExtraPropertySensor,
    TuyaHeatpumpSensor,
)
from custom_components.lunna_heat_pump.switch import TuyaHeatpumpSwitch


@pytest.fixture
def coordinator():
    return SimpleNamespace(
        device_name="Test Pump",
        device_id="test-device",
        device_info={"identifiers": {("lunna_heat_pump", "test-device")}},
    )


@pytest.mark.parametrize(
    ("entity_class", "key", "category", "enabled", "translation_key"),
    [
        (TuyaHeatpumpSwitch, "switch", None, True, "switch"),
        (TuyaHeatpumpSwitch, "mute", EntityCategory.CONFIG, False, "mute"),
        (TuyaHeatpumpSwitch, "holiday_sw", EntityCategory.CONFIG, False, "holiday_sw"),
        (TuyaHeatpumpNumber, "heat_settemp", None, True, "heat_settemp"),
        (TuyaHeatpumpNumber, "heat_settempup", EntityCategory.CONFIG, True, "heat_settempup"),
        (TuyaHeatpumpNumber, "heat_settemplow", EntityCategory.CONFIG, True, "heat_settemplow"),
        (TuyaHeatpumpSelect, "mode", None, True, "work_mode"),
        (TuyaHeatpumpSelect, "sample_fre_set", EntityCategory.CONFIG, True, "sample_frequency"),
        (TuyaHeatpumpBinarySensor, "fault", None, True, "fault"),
        (TuyaHeatpumpBinarySensor, "extra_fault", EntityCategory.DIAGNOSTIC, True, "extra_fault"),
    ],
)
def test_control_registry_defaults(
    coordinator, entity_class, key, category, enabled, translation_key
):
    entity = entity_class(coordinator, key)
    assert entity.entity_category is category
    assert entity.entity_registry_enabled_default is enabled
    assert entity.unique_id == f"test_pump_{key}"
    assert entity.translation_key == translation_key


def test_online_is_a_primary_enabled_entity(coordinator):
    entity = TuyaHeatpumpOnlineSensor(coordinator)
    assert entity.entity_category is None
    assert entity.entity_registry_enabled_default is True
    assert entity.unique_id == "test_pump_online_status"


EXPECTED_PRIMARY_SENSORS = {
    "btw_temp", "btw_inlet_temp", "btw_outlet_temp", "ambient_temp", "comp_freq",
    "dhw_temp", "heating_zone_2_temp", "heating_zone_3_temp", "power",
    "heating_capacity", "cop", "water_flow",
}

EXPECTED_ENABLED_SENSORS = {
    "btw_temp", "btw_inlet_temp", "btw_outlet_temp", "ambient_temp",
    "expansion_valve", "comp_freq", "comp_current", "dc_voltage",
    "dc_voltage_a", "dc_voltage_b", "l_pressure", "h_pressure", "l_temp",
    "h_temp", "pump_operation_hour", "comp_operation_hour",
    "pump_operation_times", "comp_operation_times", "tank_temp",
    "group1_temp_3", "high_temp",
}


def test_sensor_registry_grouping_and_defaults(coordinator):
    assert PRIMARY_SENSOR_TYPES == EXPECTED_PRIMARY_SENSORS
    entities = {
        key: TuyaHeatpumpSensor(coordinator, key) for key in SENSOR_TYPES
    }
    assert {
        key for key, entity in entities.items() if entity.entity_category is None
    } == EXPECTED_PRIMARY_SENSORS
    assert {
        key for key, entity in entities.items() if entity.entity_registry_enabled_default
    } == EXPECTED_ENABLED_SENSORS
    for key, entity in entities.items():
        if key not in EXPECTED_PRIMARY_SENSORS:
            assert entity.entity_category is EntityCategory.DIAGNOSTIC
        assert entity.unique_id == f"test_pump_{key}"
        assert entity.translation_key == key


def test_estimated_energy_disabled_and_raw_sensor_diagnostic(coordinator):
    energy = TuyaEnergySensor(coordinator)
    assert energy.entity_registry_enabled_default is False
    assert energy.entity_category is None
    assert energy.unique_id == "test_pump_total_energy"
    assert energy.translation_key == "ac_total_energy"

    raw = TuyaExtraPropertySensor(coordinator, "pg60_status")
    assert raw.entity_category is EntityCategory.DIAGNOSTIC
    assert raw.unique_id == "test-device_pg60_status"
