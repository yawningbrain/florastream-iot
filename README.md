# FloraStream

**A smart plant self-watering system: IoT sensors, streaming data and Databricks.**

[![CI](https://github.com/yawningbrain/florastream-iot/actions/workflows/ci.yml/badge.svg)](https://github.com/yawningbrain/florastream-iot/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![MicroPython](https://img.shields.io/badge/MicroPython-Pico%20W-2b2728.svg)
![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)

![Pump, motor driver, breadboard and Raspberry Pi 4B mounted on a dark panel](docs/images/hero.jpg)

FloraStream monitors a group of potted plants and waters them when they need
it. A Raspberry Pi Pico W reads capacitive soil-moisture probes, a light
sensor and an MS8607 temperature / humidity / pressure sensor, and sends the
readings over Wi-Fi to a Raspberry Pi 4B. From there the data flows through a
local Kafka broker into Databricks, where a Medallion architecture built with
Declarative Pipelines powers dashboards and a predictive watering trigger.
The same Pico W drives a 12 V peristaltic pump and four solenoid valves: on a
`WATER <plant>` command it waters that plant until its soil is moist enough,
for at most 15 seconds per cycle.

**Demo video:** [FloraStream: A Data-Driven Databricks & IoT Adventure in Plant Care](https://www.youtube.com/watch?v=xpGFJZjnEOw)

## Highlights

- **End-to-end IoT pipeline:** sensor node to Wi-Fi, HTTP, Kafka, Databricks
  Medallion pipelines, dashboards and a predictive watering trigger.
- **Safe by design:** every watering cycle is capped at 15 s, all outputs
  switch off on any error, cycles never overlap, and a master relay keeps the
  pump and valves without power outside a cycle.
- **Small, readable firmware:** MicroPython split into focused modules, with
  all pins, plants and timings in one settings file and secrets kept out of
  git.
- **Complete reference build:** parts list, wiring diagram, full connection
  tables and a first power-up checklist.
- **Tested without hardware:** a pytest suite covers the conversions, the
  MS8607 maths, the relay logic and the watering safety rules, and CI also
  compiles the firmware for MicroPython.

## Gallery

| | |
|---|---|
| ![Potted plants beside a stair rail with a small wired board on the post](docs/images/plants-overview.jpg) | ![A probe marked SOIL H3 in dark soil between stems in a patterned pot](docs/images/probe-in-pot.jpg) |
| The sensor node sits beside the plants it monitors. | A capacitive probe in one of the pots. |
| ![Overhead view of a pump connected by clear tubing to four valves, with a relay board and motor driver](docs/images/watering-board.jpg) | ![Dashboard with a soil moisture chart and temperature, pressure, humidity and light tiles](docs/images/dashboard.jpg) |
| The watering board: pump, solenoid valves, relay board and motor driver. | A plant dashboard with moisture history and a Water Plant button. |

More photos and the wiring diagram: [docs/hardware.md](docs/hardware.md).

## How it works

![System overview: sensor node, Raspberry Pi 4B, Kafka, Databricks, dashboard, and watering commands back to the Pico W](docs/images/system-overview.png)

- Every **5 minutes** the Pico W takes **50 samples** from each soil and light
  sensor through a 74HC4067 multiplexer, reads air temperature, humidity and
  pressure from the MS8607, computes mean, standard deviation, min, max and
  median, and POSTs everything as a JSON array.
- It listens on TCP port 5050 for `WATER <plant>` commands. A command opens
  that plant's valve, switches on the 12 V power relay and the pump, then
  re-checks the soil about once a second until moisture reaches the plant's
  `high_threshold`.
- **Watering is bounded:** a cycle stops after 15 s at most, every output is
  switched off on any error, a second command is refused while a cycle runs,
  and a master relay keeps the pump and valves without power outside a
  cycle.
- Status LEDs show Wi-Fi state, upload success or failure, and when a
  watering cycle is running.

This repository holds the device side and the tools to try it. The
Databricks side is described here and shown in the demo, but its code is not
included.

| Part | In this repo |
|---|---|
| Pico W firmware: sampling, statistics, upload, watering, command server | Yes, `firmware/` |
| Wiring guide and diagram for the reference build | Yes, `docs/hardware.md` |
| Test receiver that prints uploads | Yes, `examples/print_receiver.py` |
| Kafka consumer notebook, SQLite helper | Yes, `notebooks/`, `examples/` |
| HTTP receiver on the Raspberry Pi 4B that publishes to Kafka | No (interface documented) |
| Kafka broker, Databricks pipelines, dashboards, predictive trigger | No (see the demo video) |

Message format, command protocol and timing: [docs/architecture.md](docs/architecture.md).

## Quick start

You need a Raspberry Pi Pico W, a computer on the same 2.4 GHz Wi-Fi network,
and Python 3.9 or newer on that computer. Sensors and the watering board are
optional for a first test: without them the soil readings are just noise and
the MS8607 readings are left out. To build the full system, follow
[docs/hardware.md](docs/hardware.md).

### 1. Flash MicroPython onto the Pico W

1. Download the latest **Pico W** firmware (`.uf2`) from
   [micropython.org/download/RPI_PICO_W](https://micropython.org/download/RPI_PICO_W/).
2. Hold **BOOTSEL** while plugging the Pico W into USB. It mounts as a drive
   called `RPI-RP2`.
3. Copy the `.uf2` file onto that drive. The board reboots into MicroPython.

### 2. Start the test receiver on your computer

```bash
python3 examples/print_receiver.py      # listens on port 8000
```

Find your computer's IP address in the local network (for example with
`hostname -I` on Linux or `ipconfig getifaddr en0` on macOS).

### 3. Configure the firmware

```bash
cp firmware/config.example.py firmware/config.py
```

Edit `firmware/config.py`:

| Setting | What to put there |
|---|---|
| `WIFI_SSID`, `WIFI_PASSWORD` | your 2.4 GHz Wi-Fi network |
| `SERVER_URL` | `http://<your-computer-ip>:8000/receive` |
| `COMMAND_PORT` | TCP port for watering commands (default `5050`) |

`firmware/config.py` is git-ignored. Pins, plants, thresholds, timing and the
watering limit are in `firmware/settings.py`.

### 4. Copy the firmware to the Pico W and run it

With [`mpremote`](https://docs.micropython.org/en/latest/reference/mpremote.html)
(`pip install mpremote`) and the Pico W connected over USB:

```bash
make deploy          # copies firmware/*.py (with your config.py) and restarts
make repl            # log: Wi-Fi, time sync, readings, uploads (Ctrl+] to exit)
```

Without `make` (for example on Windows):

```bash
cd firmware
mpremote cp air_sensor.py command_server.py config.py hardware.py main.py ms8607.py network_setup.py readings.py sensors.py settings.py uploader.py watering.py :
mpremote reset
mpremote repl
```

`main.py` runs on every boot. After the first upload the receiver prints one
line per sensor. Thonny works too: upload the same files to the Pico's root.

### 5. Send a watering command

From your computer (the Pico's IP is printed in the REPL after it connects):

```bash
printf 'WATER SoilH3' | nc <pico-ip> 5050
# SUCCESS: Watering Plant SoilH3 initiated.
```

### 6. Run the tests (no hardware needed)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install pytest
pytest               # or: make test
```

### 7. Explore the data from Kafka (optional)

If you run a Kafka broker with an `analog_sensors` topic fed by your own
receiver:

```bash
pip install -r requirements.txt   # Kafka, pandas, Jupyter
cp .env.example .env              # then edit the broker address
set -a && source .env && set +a   # export the variables
jupyter notebook notebooks/read_kafka_readings.ipynb
```

`python examples/save_to_sqlite.py` shows how to keep readings in a local
SQLite file.

## Repository layout

```text
.
├── firmware/                    MicroPython code for the Pico W
│   ├── main.py                  starts Wi-Fi, clock, uploads and the command server
│   ├── settings.py              pins, plants, thresholds, timing, watering limit
│   ├── config.example.py        Wi-Fi and receiver template -> config.py (git-ignored)
│   ├── hardware.py              GPIO setup, LEDs, pump/relays/valves, multiplexer
│   ├── sensors.py               sampling the soil and light sensors
│   ├── air_sensor.py            MS8607 readings for the upload (optional sensor)
│   ├── ms8607.py                MS8607 I2C driver
│   ├── readings.py              conversions to %, statistics, upload record
│   ├── network_setup.py         Wi-Fi connection and clock
│   ├── uploader.py              periodic JSON upload
│   ├── watering.py              watering cycles and their safety rules
│   └── command_server.py        TCP "WATER <plant>" server
├── examples/
│   ├── print_receiver.py        minimal receiver that prints uploads
│   └── save_to_sqlite.py        store readings in a local SQLite database
├── notebooks/
│   └── read_kafka_readings.ipynb  read readings from Kafka into pandas
├── tests/                       pytest suite (runs without hardware)
├── docs/
│   ├── architecture.md          data flow, message format, protocol, timing
│   ├── hardware.md              parts, wiring guide and diagram, first power-up
│   ├── known-issues.md          limitations and what is not included
│   └── images/                  photos and diagrams
├── .github/workflows/ci.yml     tests + MicroPython compile check on every push
├── CHANGELOG.md
├── Makefile                     make test / deploy / repl / receiver
├── .env.example                 Kafka settings for the notebook
├── requirements.txt             computer-side Python dependencies
└── LICENSE
```

## Documentation

| Document | What is in it |
|---|---|
| [docs/hardware.md](docs/hardware.md) | Parts list, wiring diagram, pin map, connection tables, first power-up checklist, calibration |
| [docs/architecture.md](docs/architecture.md) | Data flow, firmware modules, upload JSON format, command protocol, watering cycle, timing |
| [docs/known-issues.md](docs/known-issues.md) | Limitations and what is not included |
| [CHANGELOG.md](CHANGELOG.md) | What changed between versions |

## Limitations

FloraStream is a prototype. The main gaps: the command port has no
authentication, `low_threshold` is not used on the device (watering only
starts on a command), failed uploads are not retried, start-up waits until
the time API answers, and the receiver and Databricks code are not published.
Full list: [docs/known-issues.md](docs/known-issues.md).

## License

Released under the [MIT License](LICENSE). Copyright (c) 2025 Nicolae Istrate.
