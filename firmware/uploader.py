# FloraStream - periodic upload of all sensor readings

import json

try:
    import asyncio
except ImportError:  # Older MicroPython builds
    import uasyncio as asyncio

import urequests

import air_sensor
import hardware
import network_setup
import readings
import sensors
import settings


def collect_records():
    """Read every sensor once and build the upload payload (blocking, ~3 s)."""
    now = network_setup.timestamp()
    records = []
    for sensor in settings.SENSORS:
        stats = sensors.read_sensor(sensor)
        print("{} : {}".format(sensor["name"], stats["converted"]["mean"]))
        records.append(readings.build_record(sensor, stats, now))
    records.extend(air_sensor.collect_records(now))
    return records


def post_records(server_url, records):
    """POST the readings as a JSON array. Returns True if a response came back."""
    try:
        response = urequests.post(
            server_url,
            headers={"Content-Type": "application/json"},
            data=json.dumps(records),
        )
        print("Data sent. Response:", response.status_code)
        response.close()
        hardware.blink_led("upload_ok")
        return True
    except Exception as error:
        print("Failed to send data:", error)
        hardware.blink_led("upload_failed")
        return False


async def upload_loop(server_url, watering, interval_s=settings.UPLOAD_INTERVAL_S):
    """Upload all readings every interval_s; skip a turn while watering."""
    while True:
        if not watering.is_busy:
            post_records(server_url, collect_records())
        await asyncio.sleep(interval_s)
