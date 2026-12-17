import pytest

import readings

SOIL = {"name": "SoilH1", "kind": "soil", "model": "Capacitive Soil Moisture Sensor v1.2",
        "units": "%", "calibration": {"dry": 60000, "wet": 17000}}
LIGHT = {"name": "Light1", "kind": "light", "model": "Photo Resistor",
         "units": "%", "calibration": {"dark": 100, "bright": 60000}}


def test_soil_moisture_endpoints_and_clamping():
    cal = SOIL["calibration"]
    assert readings.soil_moisture_percent(60000, cal) == 0
    assert readings.soil_moisture_percent(17000, cal) == 100
    assert readings.soil_moisture_percent(65000, cal) == 0
    assert readings.soil_moisture_percent(1000, cal) == 100
    assert readings.soil_moisture_percent(38500, cal) == pytest.approx(50)


def test_light_percent():
    cal = LIGHT["calibration"]
    assert readings.light_percent(100, cal) == 0
    assert readings.light_percent(60000, cal) == 100
    assert readings.light_percent(0, cal) == 0


def test_summarize():
    stats = readings.summarize([1, 2, 3, 4])
    assert stats["mean"] == 2.5
    assert stats["median"] == 2.5
    assert stats["min"] == 1 and stats["max"] == 4
    assert stats["stdev"] == pytest.approx(1.118, abs=1e-3)
    assert readings.summarize([])["mean"] is None


def test_build_record_matches_upload_format():
    stats = readings.summarize_samples(SOIL, [38500, 38500])
    record = readings.build_record(SOIL, stats, "2025-03-16 12:00:00")
    assert list(record)[:4] == ["timestamp", "sensor", "type", "units"]
    assert record["type"] == "Capacitive Soil Moisture Sensor v1.2"
    assert record["raw_stats_mean"] == 38500
    assert record["converted_stats_mean"] == pytest.approx(50)
    assert len(record) == 14
