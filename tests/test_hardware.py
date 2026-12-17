"""Output polarity, boot levels and switching order, using the fake machine module."""

import importlib

from machine import Pin

import settings


def load_hardware(monkeypatch, active_low):
    monkeypatch.setattr(settings, "RELAY_ACTIVE_LOW", active_low)
    Pin.levels.clear()
    Pin.history.clear()
    import hardware
    return importlib.reload(hardware)


VALVES = [s["valve_pin"] for s in settings.SENSORS if s["valve_pin"] is not None]


def test_everything_off_at_boot_with_active_low_relays(monkeypatch):
    load_hardware(monkeypatch, active_low=True)
    assert Pin.levels[settings.PUMP_PIN] == 0
    assert Pin.levels[settings.POWER_RELAY_PIN] == 1
    assert all(Pin.levels[gpio] == 1 for gpio in VALVES)


def test_everything_off_at_boot_with_active_high_relays(monkeypatch):
    load_hardware(monkeypatch, active_low=False)
    assert Pin.levels[settings.POWER_RELAY_PIN] == 0
    assert all(Pin.levels[gpio] == 0 for gpio in VALVES)


def test_valve_opens_before_pump_and_pump_stops_first(monkeypatch):
    hardware = load_hardware(monkeypatch, active_low=True)
    Pin.history.clear()
    hardware.watering_outputs.start("SoilH2")
    on_order = [gpio for gpio, _ in Pin.history if gpio != settings.LED_WATERING_PIN]
    assert on_order == [1, settings.POWER_RELAY_PIN, settings.PUMP_PIN]
    assert Pin.levels[1] == 0  # Active-low: LOW = valve relay on

    Pin.history.clear()
    hardware.watering_outputs.stop_all()
    off_order = [gpio for gpio, _ in Pin.history if gpio != settings.LED_WATERING_PIN]
    assert off_order[:2] == [settings.PUMP_PIN, settings.POWER_RELAY_PIN]
    assert Pin.levels[settings.PUMP_PIN] == 0
    assert Pin.levels[settings.POWER_RELAY_PIN] == 1
    assert all(Pin.levels[gpio] == 1 for gpio in VALVES)


def test_four_plants_have_valves():
    assert VALVES == [0, 1, 2, 3]


def test_missing_air_sensor_gives_no_records():
    import air_sensor
    assert air_sensor.collect_records("2025-03-16 12:00:00") == []
