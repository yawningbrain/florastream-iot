# FloraStream - Raspberry Pi Pico W firmware (MicroPython)
#
# Reads 5 capacitive soil-moisture sensors and 1 photoresistor through a
# 74HC4067 analog multiplexer, sends summary statistics as JSON over HTTP to a
# receiver every few minutes, and listens on a TCP port for "WATER <plant>"
# commands that run a watering cycle until the plant's soil moisture reaches
# its high threshold.
#
# Setup: copy config.example.py to config.py, fill in your values, then upload
# config.py and main.py to the Pico W. See docs/hardware.md for the wiring.

import network
import socket
import time
from machine import Pin, ADC, RTC
import json
import urequests
import math
from utime import sleep
import uasyncio as asyncio  # Asynchronous tasks (data loop + TCP server)

# ---------------------- Configuration --------------------------

# Network settings live in config.py (not committed). See config.example.py.
from config import WIFI_SSID, WIFI_PASSWORD, SERVER_URL, COMMAND_PORT

DEFAULT_TIMESTEP = 5 * 60   # Interval between data uploads (seconds)
WATERING_TIMESTEP = 0.5     # Interval between moisture checks while watering (seconds)
num_samples = 50            # Number of ADC samples per sensor reading
MAX_ADC_VALUE = 65535       # Full scale of ADC.read_u16()

# ---------------------- Sensors Configuration ----------------------
#
# mux_channel:    74HC4067 input channel the sensor is wired to (C0-C15)
# pin:            GPIO driven HIGH while this plant is being watered
# calibration:    raw ADC values used to map readings to 0-100 %
# low_threshold:  lower moisture bound (%) - currently informational only
# high_threshold: watering stops once the mean moisture reaches this value (%)

sensors = [
    {
        "name": "SoilH1",
        "type": "Capacitive Soil Moisture Sensor v1.2",
        "mux_channel": 0,
        "calibration": {"dry": 60000, "wet": 17000},
        "units": "%",
        "pin": 0,
        "low_threshold": 61,
        "high_threshold": 87,
    },
    {
        "name": "SoilH2",
        "type": "Capacitive Soil Moisture Sensor v1.2",
        "mux_channel": 1,
        "calibration": {"dry": 60000, "wet": 17000},
        "units": "%",
        "pin": 1,
        "low_threshold": 67,
        "high_threshold": 74,
    },
    {
        "name": "SoilH3",
        "type": "Capacitive Soil Moisture Sensor v1.2",
        "mux_channel": 2,
        "calibration": {"dry": 60000, "wet": 17000},
        "units": "%",
        "pin": 2,
        "low_threshold": 61,
        "high_threshold": 74,
    },
    {
        "name": "SoilH4",
        "type": "Capacitive Soil Moisture Sensor v1.2",
        "mux_channel": 3,
        "calibration": {"dry": 60000, "wet": 17000},
        "units": "%",
        "pin": 3,
        "low_threshold": 67,
        "high_threshold": 80,
    },
    {
        "name": "SoilH5",
        "type": "Capacitive Soil Moisture Sensor v1.2",
        "mux_channel": 4,
        "calibration": {"dry": 60000, "wet": 17000},
        "units": "%",
        "pin": 4,
        "low_threshold": 67,
        "high_threshold": 80,
    },
    {
        "name": "Light1",
        "type": "Photo Resistor",
        "mux_channel": 5,
        "calibration": {
            "dark_raw": 100,       # ADC reading in near darkness (example)
            "bright_raw": 60000    # ADC reading in very bright light (example)
        },
        "units": "%",
        "pin": 5,
        "low_threshold": None,
        "high_threshold": None,
    },
    # Add more sensors if needed...
]

# ---------------------- Hardware Setup --------------------------

# Status LEDs and watering outputs
MONITORING_PIN_MAPPING = {
    "WATERING_CYCLE_LED": 14,
    "PUMP": 15,
    "RELAY": 9,
    "WIFI_ON_LED": 10,
    "WIFI_OFF_LED": 11,
    "DATA_SENT_LED": 13,
    "DATA_SENT_LED_FAIL": 12,
}

# Multiplexer select pins (S0-S3)
MUX_PINS = [18, 19, 20, 21]

# Single ADC input pin connected to the 74HC4067 common (Z / SIG) pin
ADC_PIN = 28

# Initialize output pins from MONITORING_PIN_MAPPING
monitoring_led = {led: Pin(gpio, Pin.OUT) for led, gpio in MONITORING_PIN_MAPPING.items()}
for pin in monitoring_led.values():
    pin.value(0)  # Ensure all pins are LOW initially

# Initialize multiplexer select pins as outputs
mux_select_pins = [Pin(p, Pin.OUT) for p in MUX_PINS]

# Initialize the ADC
adc = ADC(Pin(ADC_PIN))

# Initialize RTC for timestamping
rtc = RTC()

# Initialize the per-plant watering pins from the sensors list
pins = {sensor["name"]: Pin(sensor["pin"], Pin.OUT) for sensor in sensors}
for pin in pins.values():
    pin.value(0)  # Ensure all pins are LOW initially

is_watering = False  # Global flag to manage watering state

reading_print = True  # Flag to control printing readings


def blink_led(name, blink_times=3, delay=0.1):
    """Blink one of the monitoring LEDs."""
    for _ in range(blink_times):
        monitoring_led[name].value(1)
        sleep(delay)
        monitoring_led[name].value(0)
        sleep(delay)

# ---------------------- Wi-Fi and Time Setup --------------------------

def connect_wifi(ssid, password, timeout=10):
    """Connect to the specified Wi-Fi network."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(ssid, password)

    print("Connecting to Wi-Fi...")
    start_time = time.time()
    while not wlan.isconnected():
        if time.time() - start_time > timeout:
            print("Failed to connect to Wi-Fi")
            monitoring_led["WIFI_OFF_LED"].value(1)
            return False
        time.sleep(1)
    print("Connected to Wi-Fi")
    print("Network config:", wlan.ifconfig())
    monitoring_led["WIFI_OFF_LED"].value(0)
    monitoring_led["WIFI_ON_LED"].value(1)
    return True

def set_time_from_ntp():
    """Set the RTC from an online time API (worldtimeapi.org, over HTTP).

    Note: despite the name this uses an HTTP time API, not the NTP protocol.
    The returned time is the local time of the timezone that the API derives
    from the network's public IP address.
    """
    try:
        print("Fetching time from time server...")
        response = urequests.get("http://worldtimeapi.org/api/ip")
        if response.status_code == 200:
            data = response.json()
            datetime_str = data["datetime"]  # Format: '2024-11-18T12:34:56.789123+00:00'
            date, time_part = datetime_str.split("T")
            year, month, day = map(int, date.split("-"))
            time_part = time_part.split(".")[0]  # Strip microseconds
            hour, minute, second = map(int, time_part.split(":"))
            rtc.datetime((year, month, day, 0, hour, minute, second, 0))  # Set RTC
            print(f"RTC set to: {rtc.datetime()}")
        else:
            print(f"Failed to fetch time, status code: {response.status_code}")
        response.close()
    except Exception as e:
        print(f"Error setting time: {e}")

def ensure_time_is_correct():
    """Ensure that the RTC is set to a realistic time."""
    while rtc.datetime()[0] == 2021:  # The Pico's RTC starts in 2021 after boot
        print("RTC is not set. Synchronizing time...")
        set_time_from_ntp()
        time.sleep(1)  # Wait before re-checking

# ---------------------- Sensor Reading Functions ----------------------

def set_mux_channel(channel):
    """Set the multiplexer to the specified channel (0-15)."""
    if channel < 0 or channel > 15:
        raise ValueError("Channel out of range (0-15)")
    for i in range(4):
        mux_select_pins[i].value((channel >> i) & 0x01)

def adc_to_humidity(adc_value, calibration=None):
    """Convert a soil-moisture ADC value to a moisture percentage."""
    if calibration:
        dry_val = calibration.get("dry", MAX_ADC_VALUE)
        wet_val = calibration.get("wet", 0)
        range_val = (wet_val - dry_val)
        if range_val == 0:
            return 0
        humidity_percentage = (adc_value - dry_val) / range_val * 100
        humidity_percentage = min(max(humidity_percentage, 0), 100)
    else:
        humidity_percentage = (1 - (adc_value / MAX_ADC_VALUE)) * 100
    return humidity_percentage

def adc_to_light(adc_value, calibration=None):
    """Convert ADC value to light intensity percentage."""
    if calibration and "dark_raw" in calibration and "bright_raw" in calibration:
        dark_raw = calibration["dark_raw"]
        bright_raw = calibration["bright_raw"]
        if dark_raw > bright_raw:
            dark_raw, bright_raw = bright_raw, dark_raw
        raw_clamped = min(max(adc_value, dark_raw), bright_raw)
        light_percentage = ((raw_clamped - dark_raw) / (bright_raw - dark_raw)) * 100
        return light_percentage
    else:
        return (adc_value / MAX_ADC_VALUE) * 100

def adc_to_temperature(adc_value):
    """Convert ADC value to a rough temperature (0-50 C).

    Placeholder linear mapping; no temperature sensor is configured in the
    sensors list yet.
    """
    temperature_c = (adc_value / MAX_ADC_VALUE) * 50
    return temperature_c

def read_sensor_value(sensor):
    """Read a single raw ADC value from the sensor."""
    set_mux_channel(sensor["mux_channel"])
    time.sleep(0.01)  # Small delay to ensure stable channel switching
    return adc.read_u16()

def convert_raw_to_units(sensor_type, raw_value, calibration):
    """Convert raw ADC value to appropriate units based on sensor type."""
    if sensor_type == "Capacitive Soil Moisture Sensor v1.2":
        return adc_to_humidity(raw_value, calibration)
    elif sensor_type == "Photo Resistor":
        return adc_to_light(raw_value, calibration)
    elif sensor_type == "temperature":
        return adc_to_temperature(raw_value)
    else:
        return (raw_value / MAX_ADC_VALUE) * 100  # Default normalization

def compute_statistics(values):
    """Compute mean, standard deviation, min, max, and median of values."""
    n = len(values)
    if n == 0:
        return {
            "mean": None,
            "stdev": None,
            "min": None,
            "max": None,
            "median": None
        }
    val_min = min(values)
    val_max = max(values)
    mean_val = sum(values) / n
    variance = sum((x - mean_val) ** 2 for x in values) / n
    stdev_val = math.sqrt(variance)
    sorted_vals = sorted(values)
    if n % 2 == 1:
        median_val = sorted_vals[n // 2]
    else:
        median_val = (sorted_vals[(n // 2) - 1] + sorted_vals[n // 2]) / 2
    return {
        "mean": mean_val,
        "stdev": stdev_val,
        "min": val_min,
        "max": val_max,
        "median": median_val
    }

def read_sensor_statistics(sensor, num_samples=20):
    """Take multiple readings and compute statistics."""
    raw_values = [read_sensor_value(sensor) for _ in range(num_samples)]
    raw_stats = compute_statistics(raw_values)
    calibration = sensor.get("calibration", None)
    converted_values = [convert_raw_to_units(sensor["type"], rv, calibration) for rv in raw_values]
    converted_stats = compute_statistics(converted_values)
    return {
        "raw": raw_stats,
        "converted": converted_stats
    }

def get_timestamp():
    """Return a formatted timestamp string from the RTC."""
    ts = rtc.datetime()
    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
        ts[0], ts[1], ts[2], ts[4], ts[5], ts[6]
    )

# ---------------------- Data Collection ----------------------

async def collect_and_send_data_async(time_step):
    """Asynchronously collect data and send it via HTTP."""
    while True:
        if is_watering:  # Skip data collection if watering is in progress
            await asyncio.sleep(time_step)
            continue

        data = []
        timestamp_str = get_timestamp()

        for sensor in sensors:
            stats = read_sensor_statistics(sensor, num_samples)

            # Prepare a structured dictionary for output
            sensor_data = {
                "timestamp": timestamp_str,
                "sensor": sensor["name"],
                "type": sensor["type"],
                "units": sensor["units"],
                "raw_stats_mean": stats["raw"]["mean"],
                "raw_stats_stdev": stats["raw"]["stdev"],
                "raw_stats_min": stats["raw"]["min"],
                "raw_stats_max": stats["raw"]["max"],
                "raw_stats_median": stats["raw"]["median"],
                "converted_stats_mean": stats["converted"]["mean"],
                "converted_stats_stdev": stats["converted"]["stdev"],
                "converted_stats_min": stats["converted"]["min"],
                "converted_stats_max": stats["converted"]["max"],
                "converted_stats_median": stats["converted"]["median"]
            }

            print(f"{sensor['name']} : {stats['converted']['mean']}")
            data.append(sensor_data)

        try:
            response = urequests.post(SERVER_URL, headers={'Content-Type': 'application/json'}, data=json.dumps(data))
            print(f"Data sent. Response: {response.status_code}")
            response.close()
            blink_led("DATA_SENT_LED")

        except Exception as e:
            print(f"Failed to send data: {e}")
            blink_led("DATA_SENT_LED_FAIL")

        await asyncio.sleep(time_step)

# ---------------------- Watering Task ----------------------

async def watering_task(plant_name):
    """Handle the watering process for a plant."""
    global is_watering
    is_watering = True
    monitoring_led["WATERING_CYCLE_LED"].value(1)

    try:
        # Find the sensor by name
        try:
            sensor = next(s for s in sensors if s["name"] == plant_name)
        except StopIteration:
            sensor = None

        if sensor is None:
            print(f"Invalid plant name: {plant_name}. No corresponding sensor.")
            monitoring_led["WATERING_CYCLE_LED"].value(0)
            is_watering = False
            return

        if sensor["high_threshold"] is None:
            print(f"Sensor {sensor['name']} does not have a high_threshold. Cannot perform watering.")
            monitoring_led["WATERING_CYCLE_LED"].value(0)
            is_watering = False
            return

        high_threshold = sensor["high_threshold"]

        watering_pin = pins[sensor["name"]]
        print(f"Starting watering for {sensor['name']}...")

        monitoring_led["PUMP"].value(1)
        watering_pin.value(1)  # Set pin HIGH
        monitoring_led["RELAY"].value(1)

        # NOTE: there is no maximum watering time yet - see docs/known-issues.md
        while True:
            stats = read_sensor_statistics(sensor, num_samples)

            if reading_print:
                print(f"{sensor['name']}: {stats['converted']['mean']:.2f} {sensor['units']}")

            if stats["converted"]["mean"] >= high_threshold:
                print(f"Threshold reached for {sensor['name']}. Stopping watering.")
                break
            await asyncio.sleep(WATERING_TIMESTEP)

        monitoring_led["PUMP"].value(0)
        watering_pin.value(0)  # Set pin LOW
        monitoring_led["RELAY"].value(0)
        monitoring_led["WATERING_CYCLE_LED"].value(0)

        print(f"Completed watering for {sensor['name']}.")

    except Exception as e:
        print(f"Error in watering_task for {plant_name}: {e}")

    is_watering = False

# ---------------------- Print Plant Reading ----------------------

def print_plant_reading(plant_name):
    """
    Print the readings (raw and processed statistics) for a specific plant.
    Args:
        plant_name (str): The plant name to read (e.g., "SoilH1", "SoilH2", etc.).
    """
    try:
        # Find the sensor by name
        try:
            sensor = next(s for s in sensors if s["name"] == plant_name)
        except StopIteration:
            sensor = None

        if sensor is None:
            print(f"No sensor data available for Plant {plant_name}.")
            return

        # Read and compute statistics
        stats = read_sensor_statistics(sensor, num_samples)

        # Print the readings
        print(f"Readings for {plant_name}:")
        print(f"  Raw Mean: {stats['raw']['mean']:.2f}")
        print(f"  Raw Median: {stats['raw']['median']:.2f}")
        print(f"  Converted Mean: {stats['converted']['mean']:.2f} {sensor['units']}")
        print(f"  Converted Median: {stats['converted']['median']:.2f} {sensor['units']}")

    except Exception as e:
        print(f"Error reading data for {plant_name}: {e}")

async def periodic_print_plant_reading(plant_name, interval=10):
    """
    Asynchronously print readings for a specific plant at regular intervals.
    Args:
        plant_name (str): The plant name to read (e.g., "SoilH1", "SoilH2", etc.).
        interval (int): Time interval in seconds between readings.
    """
    while True:
        print_plant_reading(plant_name)
        await asyncio.sleep(interval)

# ---------------------- TCP Command Server ----------------------

async def handle_tcp_server_async():
    """Asynchronously handle incoming TCP connections (WATER commands)."""
    addr = socket.getaddrinfo('0.0.0.0', COMMAND_PORT)[0][-1]
    server_sock = socket.socket()
    server_sock.bind(addr)
    server_sock.listen(1)

    # Keep the server socket non-blocking so we can check for new connections asynchronously
    server_sock.setblocking(False)
    print(f"TCP server listening on port {COMMAND_PORT}...")

    while True:
        try:
            # Try accepting a connection
            client_sock, client_addr = server_sock.accept()
            print(f"Accepted connection from {client_addr}")

            # Make the client socket blocking so we can do a single reliable recv()
            client_sock.setblocking(True)

            # Read data once from the client (blocking until we get something or the client closes)
            data = client_sock.recv(1024)
            if data:
                message = data.decode().strip()
                print(f"Received message: '{message}'")

                response = process_command(message)
                if response.startswith("SUCCESS"):
                    # Extract plant name and start watering
                    plant_name = message.split()[1]
                    asyncio.create_task(watering_task(plant_name))

                # Send response
                client_sock.sendall(response.encode())
                # Sleep a tiny bit so the client can read the reply before we close
                await asyncio.sleep(0.1)

            # Close client socket
            client_sock.close()

        except OSError as e:
            # errno 11 (EAGAIN) just means no incoming connection right now
            if e.errno != 11:
                print(f"TCP server error: {e}")

        # Small delay to avoid busy-looping
        await asyncio.sleep(0.1)

def process_command(command):
    """Validate a 'WATER <plant_name>' command and build the reply."""
    parts = command.split()
    if len(parts) != 2 or parts[0].upper() != "WATER":
        return "ERROR: Invalid command format. Use 'WATER <Plant_Name>'."
    plant_name = parts[1]
    # Check if plant_name exists in sensors
    try:
        sensor = next(s for s in sensors if s["name"] == plant_name)
    except StopIteration:
        sensor = None

    if sensor is None:
        return f"ERROR: Invalid plant name '{plant_name}'."
    return f"SUCCESS: Watering Plant {plant_name} initiated."

# ---------------------- Main Function ----------------------

async def main():
    # Connect to Wi-Fi, retrying until it succeeds
    wifi_on = False
    while not wifi_on:
        print("Attempting to connect to Wi-Fi...")
        if connect_wifi(WIFI_SSID, WIFI_PASSWORD):
            print("Successfully connected to Wi-Fi!")
            wifi_on = True  # Exit loop once connected
        else:
            print("Failed to connect to Wi-Fi")
            blink_led("WIFI_OFF_LED")
            # Wait before retrying
            time.sleep(2)

    # Make sure the RTC holds a real date before timestamping readings
    ensure_time_is_correct()

    # Start asynchronous tasks
    await asyncio.gather(
        collect_and_send_data_async(DEFAULT_TIMESTEP),
        handle_tcp_server_async(),
        # periodic_print_plant_reading("SoilH4", 10)  # Debug: print one plant's readings
    )

if __name__ == "__main__":
    asyncio.run(main())
