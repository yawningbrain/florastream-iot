# Known issues and limitations

FloraStream is a working prototype. This page lists what is missing or rough
in the code that is published here, so nobody mistakes it for a finished
product.

## Not included in this repository

- **The receiver on the Raspberry Pi 4B.** The Pico W POSTs to
  `SERVER_URL`, but the service that accepts those requests and publishes them
  to Kafka is not part of this repo. [architecture.md](architecture.md)
  documents the request it has to accept.
- **Kafka broker setup.** The notebook assumes a reachable broker with an
  `analog_sensors` topic; no broker configuration is provided.
- **Databricks pipelines, dashboards and the predictive watering trigger.**
  These are described in the README and shown in the demo video only.
- **Whatever sends `WATER <plant>` commands.** The device side is implemented;
  the sender is not.

## Firmware (`pico/main.py`)

### Safety

- **No maximum watering time.** A cycle only ends when the soil reading
  reaches `high_threshold`. A disconnected or misplaced sensor, an empty
  reservoir or a threshold set too high keeps the pump running indefinitely.
- **Outputs stay on after an error.** If an exception happens in the middle of
  a watering cycle, it is caught and logged, but `PUMP`, `RELAY` and the
  plant's pin are not switched off.
- **Several cycles can overlap.** A new `WATER` command is accepted while
  another cycle is running; the single `is_watering` flag does not prevent it.
- **The command port has no authentication.** Anyone on the same network who
  can reach `COMMAND_PORT` can start watering.

### Behaviour

- **No automatic watering on the device.** `low_threshold` is stored per plant
  but never used; watering only starts on a `WATER` command.
- **Blocking reads.** Sensor sampling uses blocking `time.sleep`, so the TCP
  server cannot accept connections during the ~3 s it takes to read all
  sensors. A client that connects but sends nothing also blocks the event
  loop, because the client socket is switched to blocking mode for `recv`.
- **Uploads pause during watering.** While a cycle runs, the data loop skips
  its turn and waits a full `DEFAULT_TIMESTEP` (5 min) before checking again.
- **No buffering or retry for uploads.** A failed POST loses that batch. Any
  HTTP response, including an error status, counts as success.
- **`Light1` accepts `WATER`.** The command replies `SUCCESS`, then the cycle
  exits because the light sensor has no `high_threshold`.

### Time

- `set_time_from_ntp()` uses the HTTP API at worldtimeapi.org rather than NTP.
  If that API is unreachable, `ensure_time_is_correct()` retries forever and
  the device never starts collecting data. MicroPython's built-in `ntptime`
  module would be an alternative.
- Timestamps carry no timezone offset (local time of the network's public IP).

### Sensors

- Only soil moisture (x5) and light (x1) are configured. `adc_to_temperature`
  is a placeholder linear mapping with no temperature sensor behind it, and
  there is no air-humidity sensor in this code.
- Calibration values are shared by all five soil sensors and the light values
  are marked as examples. See the calibration steps in
  [hardware.md](hardware.md).

## Notebook (`notebooks/kafka_connect_example.ipynb`)

- The plotting step is a to-do. The cell is there with comments only.
- Consumers are created without a `group_id`, so `enable_auto_commit=True`
  has no effect (kafka-python warns about this) and every run re-reads the
  topic from the beginning.

## Changes made while preparing the public version

The original prototype code was tidied before publishing. Logic is unchanged
except for these small fixes:

- Wi-Fi credentials, receiver URL and command port moved to `config.py`
  (template: `pico/config.example.py`). `SERVER_PORT` was renamed to
  `COMMAND_PORT` to make clear it is the Pico's own listening port.
- An f-string with nested double quotes was rewritten with single quotes,
  so the file also parses on CPython versions before 3.12 (current
  MicroPython accepts both).
- A call to an undefined `led_manager.blink(...)` on Wi-Fi failure was
  replaced with a small `blink_led()` helper, which the upload-status blinks
  now share as well.
- A duplicate Wi-Fi connection attempt after the retry loop was removed.
- `process_command` compared the sensor to the string `"no_sensor"`, so
  unknown plant names were accepted. It now checks for `None` and replies
  with an error.
- The watering-cycle LED is switched off when a cycle exits early, the
  Wi-Fi-off LED is cleared after a successful connection, and the time API
  response is closed after use.
- The example notebook had its outputs and editor metadata removed, its
  broker address moved to environment variables, and a comment translated to
  English.
