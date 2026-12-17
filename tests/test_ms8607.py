import pytest

import ms8607
from ms8607 import MS8607, compensate_pt, humidity_percent, prom_crc4, rh_crc8

# Example from the MS8607 / MS5637 datasheets
PROM = [0, 46372, 43981, 29059, 27842, 31553, 28165]
D1, D2 = 6465444, 8077636


def with_crc(words):
    words = list(words)
    words[0] = (prom_crc4(words) << 12) | (words[0] & 0x0FFF)
    return words


def test_datasheet_example():
    temp, pressure = compensate_pt(PROM, D1, D2)
    assert temp == 2000          # 20.00 C
    assert pressure == 110002    # 1100.02 mbar


def test_second_order_lowers_cold_readings():
    temp, _ = compensate_pt(PROM, D1, D2 - 400000)
    assert temp < 2000


def test_rh_crc8_examples():
    assert rh_crc8(0x683A) == 0x7C
    assert rh_crc8(0x4E85) == 0x6B


def test_prom_crc_detects_corruption():
    words = with_crc(PROM)
    assert prom_crc4(words) == words[0] >> 12
    words[3] ^= 0x0100
    assert prom_crc4(words) != words[0] >> 12


def test_humidity_formula_and_clamp():
    assert humidity_percent(0x8000, 20) == pytest.approx(56.5)
    assert humidity_percent(0x8000, 30) == pytest.approx(56.5 + 1.8)
    assert humidity_percent(0, 20) == 0
    assert humidity_percent(0xFFFF, 20) == 100


class FakeBus:
    def __init__(self, prom, d1, d2, rh_raw):
        self.prom, self.d1, self.d2, self.rh_raw = prom, d1, d2, rh_raw
        self.last = {}

    def writeto(self, address, data):
        self.last[address] = data[0]
        if data[0] in (ms8607.PT_CONVERT_D1, ms8607.PT_CONVERT_D2):
            self.pending = self.d1 if data[0] == ms8607.PT_CONVERT_D1 else self.d2

    def readfrom(self, address, count):
        command = self.last[address]
        if address == ms8607.RH_ADDRESS:
            return bytes([self.rh_raw >> 8, self.rh_raw & 0xFF, rh_crc8(self.rh_raw)])
        if command == ms8607.PT_ADC_READ:
            v = self.pending
            return bytes([v >> 16, (v >> 8) & 0xFF, v & 0xFF])
        word = self.prom[(command - ms8607.PT_PROM_READ) // 2]
        return bytes([word >> 8, word & 0xFF])


def test_driver_reads_all_three_values(monkeypatch):
    monkeypatch.setattr(ms8607.time, "sleep", lambda s: None)
    sensor = MS8607(FakeBus(with_crc(PROM), D1, D2, 0x8000))
    temperature, humidity, pressure = sensor.read()
    assert temperature == 20.0
    assert humidity == pytest.approx(56.5)
    assert pressure == pytest.approx(1100.02)


def test_driver_rejects_bad_prom(monkeypatch):
    monkeypatch.setattr(ms8607.time, "sleep", lambda s: None)
    bad = with_crc(PROM)
    bad[2] ^= 1
    with pytest.raises(OSError):
        MS8607(FakeBus(bad, D1, D2, 0x8000))
