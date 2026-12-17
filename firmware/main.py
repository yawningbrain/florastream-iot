# FloraStream - Raspberry Pi Pico W firmware (MicroPython)
#
# Reads soil-moisture and light sensors through a 74HC4067 multiplexer,
# uploads summary statistics as JSON every few minutes, and runs watering
# cycles on "WATER <plant>" commands received over TCP.
#
# Setup: copy config.example.py to config.py and fill it in, then copy every
# .py file in this folder to the Pico W. Pins, plants and timing: settings.py.

try:
    import asyncio
except ImportError:  # Older MicroPython builds
    import uasyncio as asyncio

import hardware  # First import: sets every output to its OFF level at boot
import command_server
import network_setup
import sensors
import settings
import uploader
from config import COMMAND_PORT, SERVER_URL, WIFI_PASSWORD, WIFI_SSID
from watering import WateringController


async def read_moisture(sensor):
    """Mean soil moisture in %, sampled without blocking the other tasks."""
    stats = await sensors.read_sensor_async(sensor)
    return stats["converted"]["mean"]


async def print_readings_loop(sensor_name, interval_s=10):
    """Debug / calibration: print one sensor's readings every interval_s."""
    sensor = sensors.find_sensor(sensor_name)
    while True:
        stats = sensors.read_sensor(sensor)
        print("Readings for {}:".format(sensor_name))
        print("  Raw mean: {:.2f}  median: {:.2f}".format(
            stats["raw"]["mean"], stats["raw"]["median"]))
        print("  Converted mean: {:.2f}  median: {:.2f} {}".format(
            stats["converted"]["mean"], stats["converted"]["median"], sensor["units"]))
        await asyncio.sleep(interval_s)


async def main():
    network_setup.connect_wifi_forever(WIFI_SSID, WIFI_PASSWORD)
    network_setup.sync_clock()

    watering = WateringController(
        outputs=hardware.watering_outputs,
        read_moisture=read_moisture,
        timeout_s=settings.WATERING_TIMEOUT_S,
        check_interval_s=settings.WATERING_CHECK_INTERVAL_S,
    )

    await asyncio.gather(
        uploader.upload_loop(SERVER_URL, watering),
        command_server.serve(COMMAND_PORT, sensors.find_sensor, watering),
        # print_readings_loop("SoilH1", 10),  # Uncomment to calibrate a sensor
    )


try:
    asyncio.run(main())
finally:
    hardware.watering_outputs.stop_all()  # Never leave the pump on
