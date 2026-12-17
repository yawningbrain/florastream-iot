# Architecture

How data moves through FloraStream, what the Pico W sends, and how often.
Everything under "Device" is implemented in [`firmware/`](../firmware). Parts
marked **not included** belong to the full project (shown in the
[demo video](https://www.youtube.com/watch?v=xpGFJZjnEOw)) but their code is
not in this repository.

![System overview](images/system-overview.png)

## Data flow

```mermaid
flowchart LR
    subgraph repo["In this repository"]
        direction TB
        pico["Pico W firmware<br/>firmware/"]
        test["Test receiver<br/>examples/print_receiver.py"]
        nb["Kafka consumer notebook<br/>notebooks/"]
        sqlite["SQLite helper<br/>examples/"]
    end

    subgraph external["Described here, not included"]
        direction TB
        recv["HTTP receiver<br/>Raspberry Pi 4B"]
        kafka[("Local Kafka broker<br/>topic: analog_sensors")]
        subgraph dbx["Databricks"]
            direction TB
            bronze["Bronze"] --> silver["Silver"] --> gold["Gold"]
            dash["Dashboards"]
            pred["Predictive watering trigger"]
        end
    end

    pico -- "HTTP POST /receive<br/>JSON array, every 5 min" --> recv
    pico -. "for testing" .-> test
    recv --> kafka
    kafka --> bronze
    gold --> dash
    gold --> pred
    pred -. "TCP: WATER &lt;plant&gt;" .-> pico
    kafka --> nb
    nb -. "optional local storage" .-> sqlite

    classDef inrepo fill:#e6f4ea,stroke:#2e7d32,color:#1b5e20;
    classDef notinrepo fill:#f5f5f5,stroke:#9e9e9e,color:#424242,stroke-dasharray: 4 3;
    class pico,test,nb,sqlite inrepo;
    class recv,kafka,bronze,silver,gold,dash,pred notinrepo;
```

1. **Device (Pico W, in repo).** Every 5 minutes the Pico W samples each soil
   and light sensor 50 times through a 74HC4067 multiplexer, takes 5 readings
   from the MS8607 air sensor, computes summary statistics and POSTs them as
   JSON to the receiver.
2. **Receiver (Raspberry Pi 4B, not included).** Accepts the POST and
   publishes the readings to a local Kafka broker. The example notebook reads
   the topic `analog_sensors` and expects each Kafka message to be one
   reading object (one element of the array below). For testing without
   Kafka, `examples/print_receiver.py` accepts the same POST and prints it.
3. **Databricks (not included).** A Medallion architecture (bronze / silver /
   gold) built with Declarative Pipelines feeds dashboards and a predictive
   watering trigger.
4. **Watering command (device side in repo).** The Pico W runs a small TCP
   server. A `WATER <plant>` command starts a watering cycle for that plant.
   The component that sends the command is not included.

## Firmware modules

| Module | Responsibility |
|---|---|
| `main.py` | Connects Wi-Fi, sets the clock, runs the upload loop and the command server |
| `settings.py` | Pins, sensors/plants, thresholds, timing, watering limit |
| `config.py` | Wi-Fi credentials, receiver URL, command port (from `config.example.py`, git-ignored) |
| `hardware.py` | GPIO outputs (active-high or active-low), status LEDs, pump / power relay / valves, multiplexer and ADC |
| `sensors.py` | Taking a soil or light reading (blocking or cooperative) |
| `air_sensor.py` | MS8607 readings as upload records; skipped when the sensor is missing |
| `ms8607.py` | MS8607 I2C driver: datasheet compensation and CRC checks (tested) |
| `readings.py` | Conversion to %, statistics, upload record (pure Python, tested) |
| `network_setup.py` | Wi-Fi connection, clock from the time API, timestamps |
| `uploader.py` | Collecting all readings and POSTing them |
| `watering.py` | Watering cycles and their safety rules (tested) |
| `command_server.py` | TCP server and command handling (tested) |

## Message format (device to receiver)

`POST <SERVER_URL>` with `Content-Type: application/json`. The body is a JSON
**array** with one object per sensor reading: `SoilH1` to `SoilH4` and
`Light1`, plus `AirTemperature`, `AirHumidity` and `AirPressure` when the
MS8607 is connected (8 objects in total). All objects in one POST share the
same timestamp.

```json
[
  {
    "timestamp": "2025-03-16 12:00:00",
    "sensor": "SoilH1",
    "type": "Capacitive Soil Moisture Sensor v1.2",
    "units": "%",
    "raw_stats_mean": 27850.0,
    "raw_stats_stdev": 380.0,
    "raw_stats_min": 27012,
    "raw_stats_max": 28690,
    "raw_stats_median": 27841.5,
    "converted_stats_mean": 74.8,
    "converted_stats_stdev": 0.88,
    "converted_stats_min": 72.8,
    "converted_stats_max": 76.7,
    "converted_stats_median": 74.8
  }
]
```

The values above are illustrative.

| Field | Meaning |
|---|---|
| `timestamp` | Pico RTC time, `YYYY-MM-DD HH:MM:SS`, no timezone offset (see "Time" below) |
| `sensor` | `SoilH1`-`SoilH4`, `Light1` (from `SENSORS` in `settings.py`) or `AirTemperature`, `AirHumidity`, `AirPressure` |
| `type` | Sensor model: `Capacitive Soil Moisture Sensor v1.2`, `Photo Resistor` or `MS8607` |
| `units` | `%` for soil and light, `C`, `%RH` and `mbar` for the air readings |
| `raw_stats_*` | mean / stdev / min / max / median of the 50 raw `read_u16()` samples (0-65535); `null` for the air readings |
| `converted_stats_*` | the same statistics after converting each sample (soil, light: %; air: 5 readings in the units above) |

**Conversions** (`readings.py`)

- Soil moisture: linear between the calibration points `dry = 60000` (0 %) and
  `wet = 17000` (100 %), clamped to 0-100 %. A *lower* raw value means *wetter*
  soil.
- Light: linear between `dark = 100` (0 %) and `bright = 60000` (100 %),
  clamped. These calibration values are examples.
- Air readings: temperature and pressure use the MS8607 datasheet's
  second-order compensation; relative humidity is compensated for
  temperature and clamped to 0-100 %.
- Standard deviation is the population standard deviation (divides by n).

**Delivery semantics.** The POST is fire-and-forget. The device does not retry
or buffer: if the request raises an exception (no network, receiver down) the
"upload failed" LED blinks and that batch is lost. Any HTTP response,
including an error status, counts as sent.

## Command protocol (anything to device)

The Pico W listens on TCP port `COMMAND_PORT` (default `5050`). One command per
connection, plain text, at most 1024 bytes, sent within 2 seconds of
connecting:

```text
WATER <plant_name>
```

- `WATER` is case-insensitive; the plant name is case-sensitive and must match
  a `name` in `SENSORS`.
- Replies:

| Reply | When |
|---|---|
| `SUCCESS: Watering Plant <name> initiated.` | A cycle started |
| `ERROR: Invalid command format. Use 'WATER <Plant_Name>'.` | Not `WATER` plus one name |
| `ERROR: Invalid plant name '<name>'.` | No sensor with that name |
| `ERROR: Cannot water <name>: <name> cannot be watered.` | The sensor has no valve or no `high_threshold` (e.g. `Light1`) |
| `ERROR: Cannot water <name>: watering <other> in progress.` | Another cycle is running |

Example from a machine on the same network:

```bash
printf 'WATER SoilH3' | nc <pico-ip> 5050
```

## Watering cycle

1. The watering LED goes on, then the plant's valve relay, the 12 V power
   relay (K5) and the pump switch on, in that order.
2. The plant's soil moisture is read (50 samples, ~0.5 s), then the cycle
   pauses 0.5 s (`WATERING_CHECK_INTERVAL_S`) and reads again.
3. The cycle ends when the first of these happens:
   - the mean moisture reaches the plant's `high_threshold`;
   - the time limit is reached: `WATERING_TIMEOUT_S` (default 15 s), never
     more than `HARD_LIMIT_S = 15` s in `watering.py`;
   - an error occurs (for example a failed reading) or the program stops.
4. In every case the pump, the power relay, **all** valves and the watering
   LED switch off (pump first).

Only one cycle runs at a time. Samples taken during watering yield to other
tasks between samples, so the time limit is enforced within a few
milliseconds and the command server keeps answering (with "in progress").
While a cycle runs, the periodic upload skips its turn. `low_threshold` is
stored per plant but not used by the firmware: deciding *when* to water is
left to the external trigger.

## Timing

| What | Value | Where |
|---|---|---|
| Upload interval | 300 s (`UPLOAD_INTERVAL_S`) + time to take the readings | `uploader.upload_loop` |
| Samples per reading | 50 (`SAMPLES_PER_READING`) | `sensors.read_sensor` |
| Mux settle time | 10 ms before each sample (`MUX_SETTLE_S`) | `hardware.read_raw` |
| One reading of all sensors | roughly 3 s (50 x 10 ms x 5, plus ~0.3 s for the MS8607) | `uploader.collect_records` |
| Moisture check while watering | every 0.5 s plus ~0.5 s sampling | `watering.WateringController` |
| Longest watering cycle | 15 s | `settings.WATERING_TIMEOUT_S`, `watering.HARD_LIMIT_S` |
| TCP accept poll | every 0.1 s; a client has 2 s to send its command | `command_server.serve` |
| Wi-Fi connect timeout | 10 s per attempt, then 2 s pause, retried forever | `network_setup.connect_wifi_forever` |

The upload readings use blocking sleeps, so the command server does not accept
connections during those ~3 s (no cycle can be running then, because uploads
are skipped while watering). See [known-issues.md](known-issues.md).

## Time

At boot, once Wi-Fi is up, the RTC is set from `http://worldtimeapi.org/api/ip`
(an HTTP time API). That API returns local time for the timezone of the
network's public IP, and the firmware stores it without the offset, so
timestamps are local wall-clock time. The firmware keeps retrying until the
RTC year is no longer 2021 (the Pico's power-on default).
