# FloraStream

**A smart plant self-watering system: IoT sensors, streaming data and Databricks.**

FloraStream monitors a group of potted plants and waters them when they need
it. A Raspberry Pi Pico W reads soil-moisture and light sensors and sends
the readings over Wi-Fi to a Raspberry Pi 4B. From there the data flows
through a local Kafka broker into Databricks, where a Medallion architecture
built with Declarative Pipelines powers real-time dashboards and a predictive
watering trigger. On the device side, the Pico W accepts `WATER <plant>`
commands over the network and runs the pump until that plant's soil is moist
enough.

This repository holds the **device firmware** and the **ingestion examples**.
The Databricks side is described below and shown in the demo, but its code is
not included.

**Demo video:** [FloraStream: A Data-Driven Databricks & IoT Adventure in Plant Care](https://www.youtube.com/watch?v=xpGFJZjnEOw)

<!-- Photo: assembled setup. Add docs/images/setup.jpg and uncomment:
![FloraStream setup](docs/images/setup.jpg)
-->
> *Photo of the assembled setup coming soon.*

## Architecture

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

Green boxes are in this repo. Grey dashed boxes are part of the full project
but not published here.

| Component | Status |
|---|---|
| Pico W firmware: sampling, statistics, JSON upload, watering control, TCP command server | In this repo |
| Kafka consumer notebook (topic to pandas DataFrame) | In this repo |
| SQLite helper for storing DataFrames locally | In this repo |
| HTTP receiver on the Raspberry Pi 4B, publishing to Kafka | Not included (interface documented) |
| Kafka broker | Not included |
| Databricks Medallion pipelines, dashboards, predictive trigger | Not included (see demo video) |

<!-- Screenshot: Databricks dashboard. Add docs/images/dashboard.png and uncomment:
![Databricks dashboard](docs/images/dashboard.png)
-->
> *Dashboard screenshot coming soon.*

More detail, including the exact JSON the device sends and the timing of each
loop: [docs/architecture.md](docs/architecture.md).

## How the device works

- Every **5 minutes** the Pico W takes **50 samples** from each sensor through
  a 74HC4067 multiplexer, computes mean, standard deviation, min, max and
  median (raw and converted to %), and POSTs them as a JSON array.
- It listens on a TCP port for `WATER <plant>` commands. A command turns on
  the pump, relay and that plant's output, then re-checks the soil about once
  a second until moisture reaches the plant's `high_threshold`.
- Status LEDs show Wi-Fi state, upload success or failure, and when a
  watering cycle is running.

## Hardware

Taken from the firmware's pin configuration:

- Raspberry Pi Pico W running MicroPython
- 74HC4067 16-channel analog multiplexer (S0-S3 on GP18-GP21, signal on GP28 / ADC2)
- 5x Capacitive Soil Moisture Sensor v1.2 (mux channels C0-C4)
- 1x photoresistor (mux channel C5)
- Status LEDs: Wi-Fi on (GP10), Wi-Fi off (GP11), data sent (GP13), send failed (GP12), watering cycle (GP14)
- Pump and relay outputs (GP15, GP9) and one watering output per plant (GP0-GP4)

Full pin map, thresholds and a calibration guide: [docs/hardware.md](docs/hardware.md).

<!-- Photos: add docs/images/wiring.jpg and docs/images/pico-w.jpg and uncomment:
![Sensor wiring close-up](docs/images/wiring.jpg)
![Pico W with status LEDs](docs/images/pico-w.jpg)
-->
> *Wiring and board photos coming soon.*

## Quick start

### 1. Flash MicroPython onto the Pico W

1. Download the latest **Pico W** firmware (`.uf2`) from
   [micropython.org/download/RPI_PICO_W](https://micropython.org/download/RPI_PICO_W/).
2. Hold **BOOTSEL** while plugging the Pico W into USB. It mounts as a drive
   called `RPI-RP2`.
3. Copy the `.uf2` file onto that drive. The board reboots into MicroPython.

The Pico W build ships with `network`, `uasyncio` and `urequests`. If yours
lacks `urequests`, install it with `mpremote mip install urequests`.

### 2. Configure Wi-Fi and the receiver

```bash
cp pico/config.example.py pico/config.py
```

Edit `pico/config.py`:

| Setting | What to put there |
|---|---|
| `WIFI_SSID`, `WIFI_PASSWORD` | your 2.4 GHz Wi-Fi network |
| `SERVER_URL` | the receiver endpoint, e.g. `http://<receiver-host>:<port>/receive` |
| `COMMAND_PORT` | TCP port the Pico listens on for watering commands (default `5050`) |

`pico/config.py` is git-ignored so credentials stay out of the repository.
Sensor calibration, thresholds and timing are at the top of `pico/main.py`.

### 3. Upload and run

Using [`mpremote`](https://docs.micropython.org/en/latest/reference/mpremote.html)
(`pip install mpremote`), or drag-and-drop with Thonny:

```bash
mpremote cp pico/config.py :config.py
mpremote cp pico/main.py :main.py
mpremote reset
mpremote repl   # watch the log: Wi-Fi, time sync, readings, upload status
```

`main.py` runs automatically on every boot.

### 4. Receive the data

The receiver is **not included** in this repository. To collect data you need
an HTTP endpoint at `SERVER_URL` that accepts a `POST` with a JSON array of
readings. To feed the rest of the pipeline it should publish each reading as
one message to the Kafka topic `analog_sensors`. The request format is
documented in [docs/architecture.md](docs/architecture.md#message-format-device-to-receiver).

### 5. Trigger a watering cycle manually

From a machine on the same network:

```bash
printf 'WATER SoilH3' | nc <pico-ip> 5050
# SUCCESS: Watering Plant SoilH3 initiated.
```

The Pico's IP address is printed in the REPL after it connects to Wi-Fi.

### 6. Explore the data from Kafka

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env            # then edit the broker address
set -a && source .env && set +a # export the variables

jupyter notebook notebooks/kafka_connect_example.ipynb
```

The notebook reads up to 200 messages from `analog_sensors` into a pandas
DataFrame and filters the converted statistics.

To try the SQLite helper on its own (it writes sample rows to `example.db`):

```bash
python examples/sqlite_example.py
```

## Repository layout

```text
.
├── pico/
│   ├── main.py                  # MicroPython firmware for the Pico W
│   └── config.example.py        # Wi-Fi / receiver / port template -> config.py
├── notebooks/
│   └── kafka_connect_example.ipynb  # read sensor readings from Kafka into pandas
├── examples/
│   └── sqlite_example.py        # save a DataFrame to a local SQLite database
├── docs/
│   ├── architecture.md          # data flow, message format, command protocol, timing
│   ├── hardware.md              # parts, pin map, thresholds, calibration
│   ├── known-issues.md          # limitations and what is not included
│   └── images/                  # photos and screenshots (see README inside)
├── .env.example                 # Kafka settings for the notebook
├── requirements.txt             # host-side Python dependencies
└── LICENSE
```

## Roadmap and known limitations

This is a prototype. The most important gaps:

- **Watering safety:** no maximum watering time, outputs are not switched off
  if an error happens mid-cycle, and overlapping cycles are possible.
- **No on-device fallback:** `low_threshold` is defined per plant but unused;
  watering only happens on a `WATER` command.
- **Robustness:** sensor sampling blocks the command server for a few seconds
  per cycle, failed uploads are not retried or buffered, and start-up waits
  forever if the time API is unreachable.
- **Sensors:** only soil moisture and light are wired up in this code; the
  temperature conversion is a placeholder and calibration is shared across
  sensors.
- **Not yet published:** the Raspberry Pi receiver, broker setup and the
  Databricks pipelines.
- **Notebook:** the plotting step is still a to-do.

Full list, plus the small fixes made while preparing this public version:
[docs/known-issues.md](docs/known-issues.md).

## License

Released under the [MIT License](LICENSE). Copyright (c) 2025 Nicolae Istrate.
