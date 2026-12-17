# Hardware

Everything on this page comes from the pin and sensor configuration in
[`pico/main.py`](../pico/main.py). Items the code does not specify (power
supply, pump model, relay module, resistor values) are left out on purpose;
check them against your own build.

<!-- Photo: wiring close-up. Add docs/images/wiring.jpg and uncomment:
![Sensor wiring close-up](images/wiring.jpg)
-->

## Parts

| Part | Qty | Used for |
|---|---|---|
| Raspberry Pi Pico W | 1 | Runs the MicroPython firmware, Wi-Fi |
| 74HC4067 16-channel analog multiplexer | 1 | Lets one ADC pin read all sensors |
| Capacitive Soil Moisture Sensor v1.2 | 5 | Soil moisture of plants `SoilH1` to `SoilH5` |
| Photoresistor (LDR) | 1 | Ambient light (`Light1`) |
| LEDs | 5 | Wi-Fi on / Wi-Fi off / data sent / send failed / watering cycle |
| Pump + relay (per your build) | - | Driven through the `PUMP`, `RELAY` and per-plant outputs |

## Pin map

GPIO numbers as used in the code, with the Pico W's physical pin number for
convenience.

### Multiplexer (74HC4067)

| 74HC4067 pin | Pico W GPIO | Physical pin |
|---|---|---|
| S0 | GP18 | 24 |
| S1 | GP19 | 25 |
| S2 | GP20 | 26 |
| S3 | GP21 | 27 |
| Z / SIG (common) | GP28 (ADC2) | 34 |

`S0` is the least significant bit of the channel number. The code never
drives the multiplexer's enable pin; on the 74HC4067 it is active-low, so it
has to be tied to GND for the multiplexer to pass signals.

### Sensors on multiplexer channels

| Mux channel | Sensor | Type |
|---|---|---|
| C0 | SoilH1 | Capacitive Soil Moisture Sensor v1.2 |
| C1 | SoilH2 | Capacitive Soil Moisture Sensor v1.2 |
| C2 | SoilH3 | Capacitive Soil Moisture Sensor v1.2 |
| C3 | SoilH4 | Capacitive Soil Moisture Sensor v1.2 |
| C4 | SoilH5 | Capacitive Soil Moisture Sensor v1.2 |
| C5 | Light1 | Photoresistor |
| C6 to C15 | free | add entries to `sensors` |

The Pico's ADC tolerates at most 3.3 V, so the sensor outputs reaching the
multiplexer must stay within that range.

### Outputs

| Name in code | GPIO | Physical pin | Behaviour |
|---|---|---|---|
| `WIFI_ON_LED` | GP10 | 14 | On once Wi-Fi is connected |
| `WIFI_OFF_LED` | GP11 | 15 | On / blinking while Wi-Fi connection fails |
| `DATA_SENT_LED` | GP13 | 17 | Blinks 3x after a successful upload |
| `DATA_SENT_LED_FAIL` | GP12 | 16 | Blinks 3x when an upload fails |
| `WATERING_CYCLE_LED` | GP14 | 19 | On during a watering cycle |
| `PUMP` | GP15 | 20 | HIGH during a watering cycle |
| `RELAY` | GP9 | 12 | HIGH during a watering cycle |

The code groups `PUMP` and `RELAY` with the status LEDs. Whether those GPIOs
drive indicator LEDs or the actual pump / relay inputs depends on your wiring.
A GPIO can only source a few milliamps at 3.3 V, so a pump always needs a relay
or transistor driver between it and the Pico.

### Per-plant outputs

Each sensor entry has a `pin`. It is configured as an output, held LOW at
boot and driven HIGH only while that plant is being watered (for example to
switch a valve or a relay channel for that plant).

| Plant | GPIO | Physical pin |
|---|---|---|
| SoilH1 | GP0 | 1 |
| SoilH2 | GP1 | 2 |
| SoilH3 | GP2 | 4 |
| SoilH4 | GP3 | 5 |
| SoilH5 | GP4 | 6 |
| Light1 | GP5 | 7 (configured, never driven: no `high_threshold`) |

## Thresholds

| Plant | `low_threshold` | `high_threshold` (watering stops here) |
|---|---|---|
| SoilH1 | 61 % | 87 % |
| SoilH2 | 67 % | 74 % |
| SoilH3 | 61 % | 74 % |
| SoilH4 | 67 % | 80 % |
| SoilH5 | 67 % | 80 % |

`low_threshold` is not used by the firmware yet (see
[known-issues.md](known-issues.md)).

## Calibrating the sensors

All five soil sensors share `{"dry": 60000, "wet": 17000}`. Capacitive
sensors vary from unit to unit, so per-sensor calibration gives better
readings:

1. Enable the debug task in `main()` by uncommenting
   `periodic_print_plant_reading("SoilH1", 10)`, and watch the REPL.
2. Note the **Raw Mean** with the sensor in dry air (or completely dry soil):
   use it as `dry`.
3. Note the **Raw Mean** with the sensor in water up to its marked line (or
   fully saturated soil): use it as `wet`.
4. Repeat per sensor and update each entry's `calibration`.

For the photoresistor, do the same with `dark_raw` (covered) and `bright_raw`
(strong light). The current values are marked as examples in the code.
