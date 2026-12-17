# FloraStream - air temperature, humidity and pressure from the MS8607
#
# Optional: if the sensor is missing or fails, uploads simply leave these
# readings out and the rest of the firmware keeps working.

from machine import I2C, Pin

import readings
import settings
from ms8607 import MS8607

MODEL = "MS8607"
QUANTITIES = (  # (sensor name in uploads, units), in the order MS8607.read() returns
    ("AirTemperature", "C"),
    ("AirHumidity", "%RH"),
    ("AirPressure", "mbar"),
)

_sensor = None


def _get_sensor():
    """The sensor, connecting on first use (and again after a failure)."""
    global _sensor
    if _sensor is None and settings.PHT_ENABLED:
        try:
            i2c = I2C(settings.PHT_I2C_ID, sda=Pin(settings.PHT_SDA_PIN),
                      scl=Pin(settings.PHT_SCL_PIN), freq=100000)
            _sensor = MS8607(i2c)
            print("MS8607 found")
        except Exception as error:  # Missing sensor must not stop the device
            print("MS8607 not available:", error)
    return _sensor


def collect_records(timestamp, samples=settings.PHT_SAMPLES):
    """Upload records for the three air readings, or [] without a sensor."""
    global _sensor
    sensor = _get_sensor()
    if sensor is None:
        return []
    try:
        measurements = [sensor.read() for _ in range(samples)]
    except Exception as error:
        print("MS8607 read failed:", error)
        _sensor = None  # Reconnect on the next upload
        return []

    records = []
    for index, (name, units) in enumerate(QUANTITIES):
        values = [m[index] for m in measurements]
        stats = {"raw": readings.summarize([]), "converted": readings.summarize(values)}
        info = {"name": name, "model": MODEL, "units": units}
        print("{} : {}".format(name, stats["converted"]["mean"]))
        records.append(readings.build_record(info, stats, timestamp))
    return records
