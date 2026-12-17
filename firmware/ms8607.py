# FloraStream - driver for the TE MS8607 pressure / humidity / temperature sensor
#
# Used on the SparkFun Qwiic PHT MS8607 board. The chip answers on two I2C
# addresses: 0x76 for pressure and temperature, 0x40 for relative humidity.
# Formulas and commands follow the MS8607-02BA01 datasheet. The maths is kept
# in pure functions (integers and arithmetic shifts, like the datasheet's
# reference code) so it can be tested on regular Python.

import time

PT_ADDRESS = 0x76
RH_ADDRESS = 0x40

# Pressure / temperature commands
PT_RESET = 0x1E
PT_PROM_READ = 0xA0          # 7 words at 0xA0, 0xA2, ... 0xAC
PT_CONVERT_D1 = 0x4A         # Pressure, OSR 8192
PT_CONVERT_D2 = 0x5A         # Temperature, OSR 8192
PT_ADC_READ = 0x00
PT_CONVERSION_S = 0.018      # Max conversion time at OSR 8192 is 17.2 ms

# Humidity commands
RH_RESET = 0xFE
RH_MEASURE_NO_HOLD = 0xF5    # No clock stretching
RH_CONVERSION_S = 0.020      # Max conversion time at 12-bit resolution is 16 ms

RH_TEMPERATURE_COEFF = -0.18  # %RH per degree C, for temperature compensation


def prom_crc4(words):
    """CRC-4 of the 7 PROM words (the CRC itself sits in bits 15-12 of word 0)."""
    n_prom = list(words[:7]) + [0]
    n_prom[0] &= 0x0FFF
    remainder = 0
    for count in range(16):
        if count % 2 == 1:
            remainder ^= n_prom[count >> 1] & 0x00FF
        else:
            remainder ^= n_prom[count >> 1] >> 8
        for _ in range(8):
            if remainder & 0x8000:
                remainder = ((remainder << 1) ^ 0x3000) & 0xFFFF
            else:
                remainder = (remainder << 1) & 0xFFFF
    return (remainder >> 12) & 0x0F


def rh_crc8(value):
    """CRC-8 of a 16-bit humidity reading (polynomial x^8+x^5+x^4+1, init 0)."""
    remainder = value << 8
    divisor = 0x988000  # 0x131 shifted to align with bit 23
    for bit in range(16):
        if remainder & (1 << (23 - bit)):
            remainder ^= divisor
        divisor >>= 1
    return remainder & 0xFF


def compensate_pt(c, d1, d2):
    """Datasheet compensation with second order. Returns (0.01 C, 0.01 mbar).

    c is the list of PROM words C0..C6, d1 / d2 the raw pressure and
    temperature conversions.
    """
    dt = d2 - (c[5] << 8)
    temp = 2000 + ((dt * c[6]) >> 23)
    off = (c[2] << 17) + ((c[4] * dt) >> 6)
    sens = (c[1] << 16) + ((c[3] * dt) >> 7)

    if temp < 2000:
        t2 = (3 * dt * dt) >> 33
        off2 = (61 * (temp - 2000) ** 2) >> 4
        sens2 = (29 * (temp - 2000) ** 2) >> 4
        if temp < -1500:
            off2 += 17 * (temp + 1500) ** 2
            sens2 += 9 * (temp + 1500) ** 2
    else:
        t2 = (5 * dt * dt) >> 38
        off2 = 0
        sens2 = 0

    temp -= t2
    off -= off2
    sens -= sens2
    pressure = (((d1 * sens) >> 21) - off) >> 15
    return temp, pressure


def humidity_percent(raw, temperature_c):
    """Relative humidity in %, compensated for temperature and clamped to 0-100."""
    rh = -6 + 125 * (raw & 0xFFFC) / 65536
    rh += (20 - temperature_c) * RH_TEMPERATURE_COEFF
    return min(max(rh, 0), 100)


class MS8607:
    """Reads temperature (C), relative humidity (%) and pressure (mbar)."""

    def __init__(self, i2c):
        self.i2c = i2c
        self.i2c.writeto(PT_ADDRESS, bytes([PT_RESET]))
        self.i2c.writeto(RH_ADDRESS, bytes([RH_RESET]))
        time.sleep(0.02)
        self.prom = [self._read_prom_word(i) for i in range(7)]
        if prom_crc4(self.prom) != self.prom[0] >> 12:
            raise OSError("MS8607 PROM CRC mismatch")

    def _read_prom_word(self, index):
        self.i2c.writeto(PT_ADDRESS, bytes([PT_PROM_READ + 2 * index]))
        data = self.i2c.readfrom(PT_ADDRESS, 2)
        return (data[0] << 8) | data[1]

    def _convert(self, command):
        self.i2c.writeto(PT_ADDRESS, bytes([command]))
        time.sleep(PT_CONVERSION_S)
        self.i2c.writeto(PT_ADDRESS, bytes([PT_ADC_READ]))
        data = self.i2c.readfrom(PT_ADDRESS, 3)
        value = (data[0] << 16) | (data[1] << 8) | data[2]
        if value == 0:
            raise OSError("MS8607 conversion not ready")
        return value

    def _read_humidity_raw(self):
        self.i2c.writeto(RH_ADDRESS, bytes([RH_MEASURE_NO_HOLD]))
        time.sleep(RH_CONVERSION_S)
        data = self.i2c.readfrom(RH_ADDRESS, 3)
        raw = (data[0] << 8) | data[1]
        if rh_crc8(raw) != data[2]:
            raise OSError("MS8607 humidity CRC mismatch")
        return raw

    def read(self):
        """One measurement: (temperature_c, humidity_percent, pressure_mbar)."""
        d1 = self._convert(PT_CONVERT_D1)
        d2 = self._convert(PT_CONVERT_D2)
        temp, pressure = compensate_pt(self.prom, d1, d2)
        temperature_c = temp / 100
        humidity = humidity_percent(self._read_humidity_raw(), temperature_c)
        return temperature_c, humidity, pressure / 100
