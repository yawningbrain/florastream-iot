# Changelog

## v2.0.0

A reorganised, safer version of the firmware with a complete reference
wiring. The upload format, the command protocol, the sensor names, the GPIO
pins, the thresholds and the timing are the same as in v1 unless listed
here.

### Watering safety

- **Hard 15 s limit per watering cycle.** `WATERING_TIMEOUT_S` in
  `settings.py` sets the limit (default 15 s). Larger, zero or missing values
  are capped to `HARD_LIMIT_S = 15` in `watering.py`. v1 watered until the
  soil reached `high_threshold`, with no time limit.
- **Outputs always switch off.** Pump, power relay, every valve and the
  watering LED switch off on every exit from a cycle: target reached, timeout, sensor error or
  cancellation (`try`/`finally`). `main.py` also switches them off if the
  program stops. In v1 an error mid-cycle left them on.
- **One cycle at a time.** A `WATER` command that arrives while a cycle runs
  is refused with `ERROR: Cannot water <plant>: watering <other> in progress.`
  v1 replied `SUCCESS` and started overlapping cycles.
- **The limit cannot be blocked by other tasks.** While watering, moisture
  samples are taken one at a time with a yield in between, and the command
  server reads clients without blocking (2 s timeout). In v1 a client that
  connected but sent nothing blocked the whole device, including a running
  cycle.

### Hardware design

- **One Pico W runs everything.** The prototype had three Pico boards; v2
  documents a single-board build with a full connection list in
  `docs/hardware.md` and a new wiring diagram.
- **Four plants, four valves.** `SoilH5` was removed (the build has four
  valves). GP4 is now free.
- **GP15 drives the pump** through the L298N (IN1), and **GP9 drives relay
  K5**, which switches the 12 V supply of the pump driver and the valves.
  Outside a cycle neither has power. (In v1 both were plain outputs named
  `PUMP` and `RELAY`; the setting is now `POWER_RELAY_PIN`.)
- **Relay polarity is configurable** with `RELAY_ACTIVE_LOW` (default
  `True`, as on common opto-isolated relay boards). In v1 every output was
  active-high. Every output is set to its OFF level the moment it is
  configured.
- **Switching order:** a cycle opens the valve, then K5, then the pump; it
  stops the pump first. v1 switched pump, valve, relay in that order.
- **MS8607 support.** New `ms8607.py` driver and `air_sensor.py`: uploads now
  include `AirTemperature` (C), `AirHumidity` (%RH) and `AirPressure` (mbar)
  records when the sensor is connected (I2C0, GP16/GP17). Without the sensor
  they are left out.

### Other behaviour changes

- A command that is not valid UTF-8 gets the usage reply. In v1 it stopped
  the command server until the next reset.
- `WATER Light1` is refused with `ERROR: Cannot water Light1: Light1 cannot be
  watered.` In v1 it replied `SUCCESS` and the cycle then did nothing.
- GP5 is no longer configured as an output. In v1 it was reserved as
  `Light1`'s watering pin but never driven.
- The command server sets `SO_REUSEADDR`, so it can listen again straight
  after a soft reset.
- Some log messages were reworded.
- The unused placeholder `adc_to_temperature()` was removed. Air temperature
  now comes from the MS8607 (see above).

### Organisation

- `pico/` is now `firmware/`, split into small modules: `settings.py` (pins,
  plants, timing), `hardware.py`, `sensors.py`, `readings.py`,
  `network_setup.py`, `uploader.py`, `watering.py`, `command_server.py` and a
  short `main.py`. Secrets stay in `config.py`.
- Clearer names, for example `PUMP_PIN`, `LED_UPLOAD_FAILED_PIN`,
  `valve_pin` (was `pin`), `UPLOAD_INTERVAL_S` (was `DEFAULT_TIMESTEP`),
  `SAMPLES_PER_READING` (was `num_samples`). The light calibration keys are
  `dark` / `bright` (were `dark_raw` / `bright_raw`).
- New `tests/` (pytest, runs on a normal computer): conversions, statistics,
  the upload record, command handling and the watering safety rules.
- New `examples/print_receiver.py`: a minimal receiver that prints uploads,
  for testing without Kafka.
- New `Makefile` (`make test`, `make deploy`, `make repl`) and a GitHub
  Actions workflow that runs the tests and compiles the firmware with
  `mpy-cross`.
- Renamed `notebooks/kafka_connect_example.ipynb` to
  `notebooks/read_kafka_readings.ipynb` and `examples/sqlite_example.py` to
  `examples/save_to_sqlite.py`.
- README and docs now include build photos, a wiring diagram and a system
  overview.

## v1.0.0

First public version: the prototype firmware, tidied, with config separated
from code. See the "Changes made while preparing the public version" section
of [docs/known-issues.md](docs/known-issues.md).
