# FloraStream - sampling the sensors

try:
    import asyncio
except ImportError:  # Older MicroPython builds
    import uasyncio as asyncio

import hardware
import readings
import settings


def find_sensor(name):
    """The sensor entry with this name, or None."""
    for sensor in settings.SENSORS:
        if sensor["name"] == name:
            return sensor
    return None


def read_sensor(sensor, samples=settings.SAMPLES_PER_READING):
    """Sample a sensor and return raw and converted statistics.

    Blocking: takes about samples x 10 ms (0.5 s with the defaults).
    """
    raw = [hardware.read_raw(sensor["mux_channel"]) for _ in range(samples)]
    return readings.summarize_samples(sensor, raw)


async def read_sensor_async(sensor, samples=settings.SAMPLES_PER_READING):
    """Same as read_sensor, but lets other tasks run between samples.

    Each sample (select channel, settle, read) is taken without yielding, so
    other tasks can never switch the multiplexer in the middle of one.
    """
    raw = []
    for _ in range(samples):
        raw.append(hardware.read_raw(sensor["mux_channel"]))
        await asyncio.sleep(0)
    return readings.summarize_samples(sensor, raw)
