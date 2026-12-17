# FloraStream - Wi-Fi connection and clock

import time

import network
import urequests
from machine import RTC

import hardware

TIME_API_URL = "http://worldtimeapi.org/api/ip"
RTC_DEFAULT_YEAR = 2021  # The Pico's RTC starts in this year after power-on

rtc = RTC()


def connect_wifi(ssid, password, timeout_s=10):
    """Try to join a Wi-Fi network once. Returns True when connected."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(ssid, password)

    print("Connecting to Wi-Fi...")
    started = time.time()
    while not wlan.isconnected():
        if time.time() - started > timeout_s:
            print("Failed to connect to Wi-Fi")
            hardware.set_led("wifi_error", True)
            return False
        time.sleep(1)
    print("Connected to Wi-Fi. Network config:", wlan.ifconfig())
    hardware.set_led("wifi_error", False)
    hardware.set_led("wifi_connected", True)
    return True


def connect_wifi_forever(ssid, password):
    """Retry connect_wifi every 2 s until it succeeds."""
    while not connect_wifi(ssid, password):
        hardware.blink_led("wifi_error")
        time.sleep(2)


def set_clock_from_time_api():
    """Set the RTC from an HTTP time API (local time of the public IP).

    The API's timezone offset is dropped, so the RTC holds local wall-clock time.
    """
    try:
        print("Fetching time from time server...")
        response = urequests.get(TIME_API_URL)
        try:
            if response.status_code == 200:
                # Format: '2024-11-18T12:34:56.789123+00:00'
                date_part, time_part = response.json()["datetime"].split("T")
                year, month, day = map(int, date_part.split("-"))
                hour, minute, second = map(int, time_part.split(".")[0].split(":"))
                rtc.datetime((year, month, day, 0, hour, minute, second, 0))
                print("RTC set to:", rtc.datetime())
            else:
                print("Failed to fetch time, status code:", response.status_code)
        finally:
            response.close()
    except Exception as error:
        print("Error setting time:", error)


def sync_clock():
    """Block until the RTC holds a real date (retries every second)."""
    while rtc.datetime()[0] == RTC_DEFAULT_YEAR:
        print("RTC is not set. Synchronizing time...")
        set_clock_from_time_api()
        time.sleep(1)


def timestamp():
    """Current RTC time as 'YYYY-MM-DD HH:MM:SS'."""
    t = rtc.datetime()
    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(t[0], t[1], t[2], t[4], t[5], t[6])
