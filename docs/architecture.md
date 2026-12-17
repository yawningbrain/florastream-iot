# Architecture

This page describes how data moves through FloraStream, what the Pico W
actually sends, and how often. Everything under "Device" is implemented in
[`pico/main.py`](../pico/main.py). Parts marked **not included** are part of
the full project (shown in the [demo video](https://www.youtube.com/watch?v=xpGFJZjnEOw))
but their code is not in this repository.

## Data flow

```mermaid
flowchart LR
    subgraph repo["In this repository"]
        direction TB
        pico["Pico W firmware<br/>pico/main.py"]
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
            dash["Real-time dashboards"]
            pred["Predictive watering trigger"]
        end
    end

    pico -- "HTTP POST /receive<br/>JSON array, every 5 min" --> recv
    recv --> kafka
    kafka --> bronze
    gold --> dash
    gold --> pred
    pred -. "TCP: WATER &lt;plant&gt;" .-> pico
    kafka --> nb
    nb -. "optional local storage" .-> sqlite

    classDef inrepo fill:#e6f4ea,stroke:#2e7d32,color:#1b5e20;
    classDef notinrepo fill:#f5f5f5,stroke:#9e9e9e,color:#424242,stroke-dasharray: 4 3;
    class pico,nb,sqlite inrepo;
    class recv,kafka,bronze,silver,gold,dash,pred notinrepo;
```

1. **Device (Pico W, in repo).** Every 5 minutes the Pico W samples each
   sensor 50 times through a 74HC4067 multiplexer, computes summary statistics
   and POSTs them as JSON to the receiver.
2. **Receiver (Raspberry Pi 4B, not included).** Accepts the POST and
   publishes the readings to a local Kafka broker. The example notebook reads
   the topic `analog_sensors` and expects each Kafka message to be one
   reading object (one element of the array below).
3. **Databricks (not included).** A Medallion architecture (bronze / silver /
   gold) built with Declarative Pipelines feeds real-time dashboards and a
   predictive watering trigger.
4. **Watering command (device side in repo).** The Pico W runs a small TCP
   server. A `WATER <plant>` command starts a watering cycle for that plant.
   The component that sends the command is not included.

## Message format (device to receiver)

`POST <SERVER_URL>` with `Content-Type: application/json`. The body is a JSON
**array** with one object per configured sensor (6 with the default
configuration: `SoilH1` to `SoilH5` and `Light1`). All objects in one POST share
the same timestamp.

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
| `sensor` | Sensor name from the `sensors` list, e.g. `SoilH1`, `Light1` |
| `type` | `Capacitive Soil Moisture Sensor v1.2` or `Photo Resistor` |
| `units` | Always `%` with the current sensors |
| `raw_stats_*` | mean / stdev / min / max / median of the 50 raw `read_u16()` samples (0-65535) |
| `converted_stats_*` | the same statistics after converting each sample to a percentage |

**Conversions**

- Soil moisture: linear between the calibration points `dry = 60000` (0 %) and
  `wet = 17000` (100 %), clamped to 0-100 %. A *lower* raw value means *wetter*
  soil.
- Light: linear between `dark_raw = 100` (0 %) and `bright_raw = 60000`
  (100 %), clamped. These calibration values are marked as examples in the code.
- Standard deviation is the population standard deviation (divides by n).

**Delivery semantics.** The POST is fire-and-forget. The device does not retry
or buffer: if the request raises an exception (no network, receiver down) the
red "send failed" LED blinks and that batch is lost. Any HTTP response,
including an error status, counts as sent.

## Command protocol (anything to device)

The Pico W listens on TCP port `COMMAND_PORT` (default `5050`). One command per
connection, plain text, read with a single `recv(1024)`:

```text
WATER <plant_name>
```

- `WATER` is case-insensitive; the plant name is case-sensitive and must match
  a `name` in the `sensors` list.
- Replies: `SUCCESS: Watering Plant <name> initiated.` or
  `ERROR: Invalid command format. Use 'WATER <Plant_Name>'.` /
  `ERROR: Invalid plant name '<name>'.`
- On success a watering cycle starts in the background. `Light1` is accepted
  but the cycle exits immediately because it has no `high_threshold`.

Example from a machine on the same network:

```bash
printf 'WATER SoilH3' | nc <pico-ip> 5050
```

## Watering cycle

1. Watering-cycle LED, `PUMP`, `RELAY` and the plant's own output pin go HIGH.
2. Every ~0.5 s (plus ~0.5 s of sampling) the plant's soil moisture is read.
3. When the mean converted moisture reaches the plant's `high_threshold`, all
   those outputs go LOW again.

While a cycle runs, the periodic upload is skipped. `low_threshold` is stored
per plant but not used by the firmware: deciding *when* to water is left to
the external trigger.

## Timing

| What | Value | Where |
|---|---|---|
| Upload interval | 300 s (`DEFAULT_TIMESTEP`) + time to take the readings | `collect_and_send_data_async` |
| Samples per reading | 50 (`num_samples`) | `read_sensor_statistics` |
| Mux settle time | 10 ms before each sample | `read_sensor_value` |
| One reading of all 6 sensors | roughly 3 s (50 x 10 ms x 6, plus ADC time) | |
| Moisture check while watering | every 0.5 s (`WATERING_TIMESTEP`) plus ~0.5 s sampling | `watering_task` |
| TCP accept poll | every 0.1 s | `handle_tcp_server_async` |
| Wi-Fi connect timeout | 10 s per attempt, then 2 s pause, retried forever | `main` / `connect_wifi` |

Sampling uses blocking `time.sleep`, so while the device is reading sensors the
TCP server does not accept connections. See [known-issues.md](known-issues.md).

## Time

At boot, once Wi-Fi is up, the RTC is set from `http://worldtimeapi.org/api/ip`
(an HTTP time API, despite the function being called `set_time_from_ntp`).
That API returns local time for the timezone of the network's public IP, and
the firmware stores it without the offset, so timestamps are local wall-clock
time. The firmware keeps retrying until the RTC year is no longer 2021 (the
Pico's power-on default).
