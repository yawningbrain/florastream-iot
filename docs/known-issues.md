# Known issues and limitations

FloraStream is a working prototype. This page lists what is missing or rough
in the published code, so nobody mistakes it for a finished product. Issues
fixed in v2 are listed at the end.

## Not included in this repository

- **The receiver on the Raspberry Pi 4B.** The Pico W POSTs to `SERVER_URL`,
  but the service that publishes those readings to Kafka is not part of this
  repo. [architecture.md](architecture.md) documents the request it has to
  accept, and `examples/print_receiver.py` is a stand-in for testing.
- **Kafka broker setup.** The notebook assumes a reachable broker with an
  `analog_sensors` topic; no broker configuration is provided.
- **Databricks pipelines, dashboards and the predictive watering trigger.**
  These are described in the README and shown in the demo video only.
- **Whatever sends `WATER <plant>` commands.** The device side is implemented;
  the sender is not.

## Firmware

### Safety

- **The command port has no authentication.** Anyone on the same network who
  can reach `COMMAND_PORT` can start watering. Each cycle is limited to 15 s,
  but nothing limits how many cycles are started one after another.
- **No hardware watchdog.** If the firmware hangs outside a watering cycle
  nothing restarts it. (Inside a cycle the time limit and `finally` handle
  errors.)
- **Not yet tested on the final wiring.** The v2 wiring in
  [hardware.md](hardware.md) is a cleaned-up design based on the prototype;
  follow the first power-up checklist there before the first wet run.
- **No water-level sensing.** The pump can run dry if the reservoir is empty
  (each cycle is still limited to 15 s).

### Behaviour

- **No automatic watering on the device.** `low_threshold` is stored per plant
  but never used; watering only starts on a `WATER` command.
- **Blocking upload readings.** Taking the upload readings uses blocking
  sleeps, so the command server cannot accept connections during the ~3 s it
  takes to read all sensors.
- **Uploads pause during watering.** While a cycle runs, the upload loop skips
  its turn and waits a full `UPLOAD_INTERVAL_S` (5 min) before trying again.
- **No buffering or retry for uploads.** A failed POST loses that batch. Any
  HTTP response, including an error status, counts as success, and a
  receiver that accepts the connection but never answers stalls the device.

### Time

- The clock is set from the HTTP API at worldtimeapi.org rather than NTP. If
  that API is unreachable, `sync_clock()` retries forever and the device
  never starts collecting data. MicroPython's built-in `ntptime` module would
  be an alternative.
- Timestamps carry no timezone offset (local time of the network's public IP).

### Sensors

- Calibration values are shared by all four soil sensors, and the light values
  are examples. See the calibration steps in [hardware.md](hardware.md).

## Notebook (`notebooks/read_kafka_readings.ipynb`)

- The plotting step is a to-do. The cell is there with comments only.
- Consumers are created without a `group_id`, so `enable_auto_commit=True`
  has no effect (kafka-python warns about this) and every run re-reads the
  topic from the beginning.

## Fixed in v2

See [CHANGELOG.md](../CHANGELOG.md) for details.

- No maximum watering time: now at most 15 s per cycle.
- Outputs stayed on after an error mid-cycle: now always switched off.
- Overlapping watering cycles: a second command is now refused.
- A client that connected without sending anything blocked the device: it now
  times out after 2 s without blocking other tasks.
- `WATER Light1` replied `SUCCESS`: it is now refused.
- The unused temperature placeholder conversion was removed.
- The MS8607 air sensor was not read: it now is.
- Relay polarity was not configurable: see `RELAY_ACTIVE_LOW`.

## Changes made while preparing the first public version (v1)

The original prototype code was tidied before publishing. Logic was unchanged
except for these small fixes:

- Wi-Fi credentials, receiver URL and command port moved to `config.py`
  (template: `config.example.py`). `SERVER_PORT` was renamed to
  `COMMAND_PORT` to make clear it is the Pico's own listening port.
- An f-string with nested double quotes was rewritten so the file also parses
  on CPython versions before 3.12.
- A call to an undefined `led_manager.blink(...)` on Wi-Fi failure was
  replaced with a small `blink_led()` helper.
- A duplicate Wi-Fi connection attempt after the retry loop was removed.
- Unknown plant names in `WATER` commands were accepted; they are now
  rejected with an error.
- The watering LED is switched off when a cycle exits early, the Wi-Fi error
  LED is cleared after a successful connection, and the time API response is
  closed after use.
- The example notebook had its outputs and editor metadata removed, its
  broker address moved to environment variables, and a comment translated to
  English.
