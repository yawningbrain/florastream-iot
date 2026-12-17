# FloraStream - device settings (pins, plants, timing, watering limits)
#
# Everything here is safe to commit. Secrets (Wi-Fi, receiver URL) live in
# config.py, created from config.example.py.

# ---------------------------------------------------------------- Timing --

UPLOAD_INTERVAL_S = 5 * 60   # Pause between two uploads of all readings
SAMPLES_PER_READING = 50     # ADC samples averaged into one reading
MUX_SETTLE_S = 0.01          # Wait after switching the multiplexer channel

# ------------------------------------------------------------- Watering --

WATERING_CHECK_INTERVAL_S = 0.5  # Pause between moisture checks while watering

# Longest a single watering cycle may run. Values above the hard limit in
# watering.py (15 s) are capped to it.
WATERING_TIMEOUT_S = 15

# ------------------------------------------------------------ GPIO pins --
#
# One Pico W runs everything. See docs/hardware.md for the full wiring.

# 74HC4067 analog multiplexer
MUX_SELECT_PINS = (18, 19, 20, 21)  # S0, S1, S2, S3 (S0 = least significant bit)
MUX_SIGNAL_PIN = 28                 # Z / SIG common pin -> ADC2

# Pump: L298N motor driver input IN1 (IN2 tied to GND, ENA jumper fitted).
# HIGH = pump runs.
PUMP_PIN = 15

# Relay K5 on the relay board: switches the 12 V supply of the valves and the
# pump driver. Nothing can get water while it is off.
POWER_RELAY_PIN = 9

# Relay board input logic. Most opto-isolated relay boards switch a relay on
# when its IN pin is pulled LOW. Set to False for a board that switches on HIGH.
RELAY_ACTIVE_LOW = True

# Status LEDs
LED_WIFI_CONNECTED_PIN = 10
LED_WIFI_ERROR_PIN = 11
LED_UPLOAD_OK_PIN = 13
LED_UPLOAD_FAILED_PIN = 12
LED_WATERING_PIN = 14

# SparkFun Qwiic PHT MS8607 (temperature, humidity, pressure) on I2C0
PHT_ENABLED = True        # The firmware also runs without the sensor
PHT_I2C_ID = 0
PHT_SDA_PIN = 16
PHT_SCL_PIN = 17
PHT_SAMPLES = 5           # Readings averaged per upload

# --------------------------------------------------------------- Sensors --
#
# name           Sensor / plant name used in uploads and WATER commands
# kind           "soil" or "light" (selects the conversion to %)
# model          Sensor model, sent with every reading
# mux_channel    74HC4067 input the sensor is wired to (C0-C15)
# valve_pin      GPIO of the relay (K1-K4) that opens this plant's valve (None = not waterable)
# calibration    Raw ADC values that map to 0 % and 100 %
# low_threshold  Lower moisture bound in % (informational, not used on the device)
# high_threshold Watering stops once the mean moisture reaches this value (%)

SOIL_SENSOR_MODEL = "Capacitive Soil Moisture Sensor v1.2"
SOIL_CALIBRATION = {"dry": 60000, "wet": 17000}


def _soil(name, mux_channel, valve_pin, low_threshold, high_threshold):
    return {
        "name": name,
        "kind": "soil",
        "model": SOIL_SENSOR_MODEL,
        "mux_channel": mux_channel,
        "valve_pin": valve_pin,
        "calibration": SOIL_CALIBRATION,
        "units": "%",
        "low_threshold": low_threshold,
        "high_threshold": high_threshold,
    }


SENSORS = [
    #     name      mux  valve  low  high
    _soil("SoilH1", 0,   0,     61,  87),
    _soil("SoilH2", 1,   1,     67,  74),
    _soil("SoilH3", 2,   2,     61,  74),
    _soil("SoilH4", 3,   3,     67,  80),
    {
        "name": "Light1",
        "kind": "light",
        "model": "Photo Resistor",
        "mux_channel": 5,
        "valve_pin": None,
        "calibration": {"dark": 100, "bright": 60000},  # Example values
        "units": "%",
        "low_threshold": None,
        "high_threshold": None,
    },
]
