# FloraStream - GPIO setup, status LEDs, watering outputs and the multiplexer

import time

from machine import ADC, Pin

import settings

# ------------------------------------------------------------ Outputs --

status_leds = {
    "wifi_connected": Pin(settings.LED_WIFI_CONNECTED_PIN, Pin.OUT, value=0),
    "wifi_error": Pin(settings.LED_WIFI_ERROR_PIN, Pin.OUT, value=0),
    "upload_ok": Pin(settings.LED_UPLOAD_OK_PIN, Pin.OUT, value=0),
    "upload_failed": Pin(settings.LED_UPLOAD_FAILED_PIN, Pin.OUT, value=0),
    "watering": Pin(settings.LED_WATERING_PIN, Pin.OUT, value=0),
}


class Output:
    """A digital output that knows whether it is active-high or active-low.

    The pin is driven to its OFF level as soon as it is created, so a load
    never switches on while the firmware boots.
    """

    def __init__(self, gpio, active_low=False):
        self._on_level = 0 if active_low else 1
        self._pin = Pin(gpio, Pin.OUT, value=1 - self._on_level)

    def on(self):
        self._pin.value(self._on_level)

    def off(self):
        self._pin.value(1 - self._on_level)


# Pump via the L298N (IN1, active-high) and the relay board channels
pump = Output(settings.PUMP_PIN)
power_relay = Output(settings.POWER_RELAY_PIN, settings.RELAY_ACTIVE_LOW)

# One valve relay per waterable plant, keyed by sensor name
valves = {
    sensor["name"]: Output(sensor["valve_pin"], settings.RELAY_ACTIVE_LOW)
    for sensor in settings.SENSORS
    if sensor["valve_pin"] is not None
}


def set_led(name, on):
    status_leds[name].value(1 if on else 0)


def blink_led(name, times=3, delay_s=0.1):
    """Blink a status LED (blocking, about 0.6 s with the defaults)."""
    led = status_leds[name]
    for _ in range(times):
        led.value(1)
        time.sleep(delay_s)
        led.value(0)
        time.sleep(delay_s)


class WateringOutputs:
    """Valves, power relay, pump and watering LED, as used by watering.py.

    Switching order protects the pump: the valve opens before the pump
    starts, and the pump stops before any valve closes.
    """

    def start(self, plant_name):
        set_led("watering", True)
        valves[plant_name].on()
        power_relay.on()
        pump.on()

    def stop_all(self):
        """Switch every watering output off. Safe to call at any time."""
        pump.off()
        power_relay.off()
        for valve in valves.values():
            valve.off()
        set_led("watering", False)


watering_outputs = WateringOutputs()

# ---------------------------------------------------------- Multiplexer --

_mux_select = [Pin(gpio, Pin.OUT, value=0) for gpio in settings.MUX_SELECT_PINS]
_adc = ADC(Pin(settings.MUX_SIGNAL_PIN))


def select_mux_channel(channel):
    """Route multiplexer input C<channel> (0-15) to the ADC."""
    if not 0 <= channel <= 15:
        raise ValueError("Mux channel out of range (0-15)")
    for bit, pin in enumerate(_mux_select):
        pin.value((channel >> bit) & 1)


def read_raw(mux_channel):
    """One raw ADC sample (0-65535) from a multiplexer channel."""
    select_mux_channel(mux_channel)
    time.sleep(settings.MUX_SETTLE_S)
    return _adc.read_u16()
