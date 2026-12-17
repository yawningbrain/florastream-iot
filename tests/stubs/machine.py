"""Minimal stand-in for MicroPython's machine module, for the tests."""


class Pin:
    OUT = 1
    levels = {}   # gpio -> current level, shared by all pins
    history = []  # (gpio, level) in the order they were set

    def __init__(self, gpio, mode=None, value=None):
        self.gpio = gpio
        if value is not None:
            self.value(value)

    def value(self, level=None):
        if level is None:
            return Pin.levels.get(self.gpio, 0)
        Pin.levels[self.gpio] = level
        Pin.history.append((self.gpio, level))


class ADC:
    def __init__(self, pin):
        pass

    def read_u16(self):
        return 40000


class RTC:
    def datetime(self, value=None):
        return (2025, 3, 16, 0, 12, 0, 0, 0)


class I2C:
    """Behaves like a bus with no devices: every transfer fails."""

    def __init__(self, *args, **kwargs):
        pass

    def writeto(self, address, data):
        raise OSError(19, "no device")

    def readfrom(self, address, count):
        raise OSError(19, "no device")
