"""Verify raw diagnostics can be hidden and restored without losing registry IDs."""

from dataclasses import dataclass
from types import SimpleNamespace

import pytest

pytest.importorskip("homeassistant")
pytest.importorskip("tinytuya")

from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory

from custom_components.lunna_heat_pump import sensor as sensor_platform
from custom_components.lunna_heat_pump.const import DOMAIN


DEVICE_ID = "fixture_device"
ENTRY_ID = "fixture_config_entry"


@pytest.fixture
def coordinator():
    # Deliberately reproduce the name/ID collision where fixed and raw
    # entities have the same unique-ID prefix.
    return SimpleNamespace(device_id=DEVICE_ID, device_name=DEVICE_ID)


@pytest.mark.parametrize(
    ("unique_id", "expected"),
    [
        (f"{DEVICE_ID}_pg60_status", "pg60_status"),
        (f"{DEVICE_ID}_pg60_status_14", "pg60_status_14"),
        (f"{DEVICE_ID}_pg60_group1", "pg60_group1"),
        (f"{DEVICE_ID}_sample_fre_set", "sample_fre_set"),
        (f"{DEVICE_ID}_arbitrary_raw_code", "arbitrary_raw_code"),
        (f"{DEVICE_ID}_", None),
        (DEVICE_ID, None),
        ("other_device_pg60_status", None),
        (f"{DEVICE_ID}_btw_temp", None),
        (f"{DEVICE_ID}_tank_temp", None),
        (f"{DEVICE_ID}_l_pressure", None),
        (f"{DEVICE_ID}_total_energy", None),
        (f"{DEVICE_ID}_calculated_power", None),
    ],
)
def test_raw_property_code(coordinator, unique_id, expected):
    assert sensor_platform._raw_property_code(unique_id, coordinator) == expected


@dataclass
class FakeEntry:
    entity_id: str
    unique_id: str
    config_entry_id: str = ENTRY_ID
    platform: str = DOMAIN
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    disabled_by: er.RegistryEntryDisabler | None = None
    name: str = "Keep my custom name"


class FakeRegistry:
    """Record public registry calls and reflect updates for later reloads."""

    def __init__(self, entries):
        self.entries = {entry.entity_id: entry for entry in entries}
        self.updates = []

    def async_update_entity(self, entity_id, **changes):
        # The integration is allowed to change only the disabled reason.
        assert set(changes) == {"disabled_by"}
        self.updates.append((entity_id, changes["disabled_by"]))
        entry = self.entries[entity_id]
        entry.disabled_by = changes["disabled_by"]
        return entry


def _raw_entry(code, **kwargs):
    return FakeEntry(f"sensor.raw_{code}", f"{DEVICE_ID}_{code}", **kwargs)


@pytest.fixture
def registry(monkeypatch):
    disabler = er.RegistryEntryDisabler
    entries = [
        _raw_entry("pg60_status"),
        _raw_entry("pg60_group1", disabled_by=disabler.USER),
        _raw_entry("pg60_group2", disabled_by=disabler.INTEGRATION),
        _raw_entry("pg60_group3", disabled_by=disabler.DEVICE),
        _raw_entry("pg60_group4", disabled_by=disabler.CONFIG_ENTRY),
        _raw_entry("extra_fault", disabled_by=disabler.HASS),
        _raw_entry("other_config", config_entry_id="another_config_entry"),
        _raw_entry("other_platform", platform="another_integration"),
        FakeEntry("binary_sensor.raw_other_domain", f"{DEVICE_ID}_other_domain"),
        _raw_entry("primary", entity_category=None),
        _raw_entry("setting", entity_category=EntityCategory.CONFIG),
        FakeEntry("sensor.normal_pressure", f"{DEVICE_ID}_l_pressure"),
        FakeEntry("sensor.normal_tank", f"{DEVICE_ID}_tank_temp"),
        FakeEntry("sensor.normal_energy", f"{DEVICE_ID}_total_energy"),
        FakeEntry("sensor.foreign_device", "foreign_device_pg60_status"),
    ]
    fake_registry = FakeRegistry(entries)

    monkeypatch.setattr(sensor_platform.er, "async_get", lambda _hass: fake_registry)

    def entries_for_config_entry(actual_registry, entry_id):
        assert actual_registry is fake_registry
        assert entry_id == ENTRY_ID
        return [
            entry for entry in fake_registry.entries.values()
            if entry.config_entry_id == entry_id
        ]

    monkeypatch.setattr(
        sensor_platform.er, "async_entries_for_config_entry", entries_for_config_entry
    )
    return fake_registry


def test_sync_raw_property_registry_round_trip(registry, coordinator):
    disabler = er.RegistryEntryDisabler
    config_entry = SimpleNamespace(entry_id=ENTRY_ID)
    hass = SimpleNamespace()
    expected_codes = {
        "pg60_status", "pg60_group1", "pg60_group2", "pg60_group3",
        "pg60_group4", "extra_fault",
    }
    initial_metadata = {
        key: (entry.entity_id, entry.unique_id, entry.name, entry.entity_category)
        for key, entry in registry.entries.items()
    }
    initial_disabled = {
        key: entry.disabled_by for key, entry in registry.entries.items()
    }

    def sync(include_all):
        return sensor_platform._sync_raw_property_registry(
            hass, config_entry, coordinator, include_all
        )

    # Turning the option off disables only currently enabled raw entities.
    assert sync(False) == expected_codes
    assert registry.updates == [("sensor.raw_pg60_status", disabler.INTEGRATION)]
    assert sync(False) == expected_codes
    assert len(registry.updates) == 1  # Already disabled; no repeated event.

    # Turning it back on restores only entries disabled by the integration.
    registry.updates.clear()
    assert sync(True) == expected_codes
    assert set(registry.updates) == {
        ("sensor.raw_pg60_status", None),
        ("sensor.raw_pg60_group2", None),
    }
    assert sync(True) == expected_codes
    assert len(registry.updates) == 2  # Idempotent delayed HA reload.

    for key, entry in registry.entries.items():
        assert (entry.entity_id, entry.unique_id, entry.name, entry.entity_category) == (
            initial_metadata[key]
        )
        if key in {"sensor.raw_pg60_status", "sensor.raw_pg60_group2"}:
            assert entry.disabled_by is None
        else:
            # USER, DEVICE, CONFIG_ENTRY, HASS, other config/platform/domain,
            # non-diagnostics, and all fixed sensors remain untouched.
            assert entry.disabled_by == initial_disabled[key]

    # A subsequent off transition disables both now-enabled raw entries.
    registry.updates.clear()
    assert sync(False) == expected_codes
    assert set(registry.updates) == {
        ("sensor.raw_pg60_status", disabler.INTEGRATION),
        ("sensor.raw_pg60_group2", disabler.INTEGRATION),
    }
