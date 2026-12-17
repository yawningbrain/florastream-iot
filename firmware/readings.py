# FloraStream - turning raw ADC samples into readings
#
# Pure functions with no hardware access, so they also run (and are tested)
# on regular Python.

import math

MAX_ADC_VALUE = 65535  # Full scale of ADC.read_u16()


def soil_moisture_percent(raw, calibration):
    """Map a raw soil-sensor value to 0-100 % (lower raw value = wetter)."""
    dry = calibration.get("dry", MAX_ADC_VALUE)
    wet = calibration.get("wet", 0)
    if wet == dry:
        return 0
    percent = (raw - dry) / (wet - dry) * 100
    return min(max(percent, 0), 100)


def light_percent(raw, calibration):
    """Map a raw photoresistor value to 0-100 %."""
    dark = calibration["dark"]
    bright = calibration["bright"]
    if dark > bright:
        dark, bright = bright, dark
    clamped = min(max(raw, dark), bright)
    return (clamped - dark) / (bright - dark) * 100


def to_percent(sensor, raw):
    """Convert a raw value using the conversion for the sensor's kind."""
    calibration = sensor.get("calibration")
    if sensor["kind"] == "soil" and calibration:
        return soil_moisture_percent(raw, calibration)
    if sensor["kind"] == "light" and calibration:
        return light_percent(raw, calibration)
    return raw / MAX_ADC_VALUE * 100  # Plain normalisation


def summarize(values):
    """Mean, population standard deviation, min, max and median."""
    n = len(values)
    if n == 0:
        return {"mean": None, "stdev": None, "min": None, "max": None, "median": None}
    mean = sum(values) / n
    variance = sum((x - mean) ** 2 for x in values) / n
    ordered = sorted(values)
    if n % 2:
        median = ordered[n // 2]
    else:
        median = (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    return {
        "mean": mean,
        "stdev": math.sqrt(variance),
        "min": ordered[0],
        "max": ordered[-1],
        "median": median,
    }


def summarize_samples(sensor, raw_samples):
    """Statistics of the raw samples and of the samples converted to %."""
    return {
        "raw": summarize(raw_samples),
        "converted": summarize([to_percent(sensor, raw) for raw in raw_samples]),
    }


def build_record(sensor, stats, timestamp):
    """One element of the JSON array uploaded to the receiver."""
    record = {
        "timestamp": timestamp,
        "sensor": sensor["name"],
        "type": sensor["model"],
        "units": sensor["units"],
    }
    for group in ("raw", "converted"):
        for stat in ("mean", "stdev", "min", "max", "median"):
            record[group + "_stats_" + stat] = stats[group][stat]
    return record
