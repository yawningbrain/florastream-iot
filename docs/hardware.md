# Hardware

This page describes the reference build for the v2 firmware: **one Pico W**
reads the sensors and drives the watering board. Pins come from
[`firmware/settings.py`](../firmware/settings.py). The prototype in the photos
grew over several iterations (it has three Pico boards and a few spare
parts); the wiring below is the cleaned-up design that the firmware expects.

![Overhead view of the watering board: pump, tubing to four solenoid valves, relay board and motor driver](images/watering-board.jpg)

> **Safety first.** Wire and test everything with the 12 V supply
> disconnected, then with the pump and valves disconnected, before the first
> wet run. Never connect a pump or valve directly to a GPIO.

## Parts

| Part | Qty | Used for |
|---|---|---|
| Raspberry Pi Pico W | 1 | Runs the firmware, Wi-Fi |
| Capacitive Soil Moisture Sensor v1.2 | 4 | Soil moisture of `SoilH1` to `SoilH4` |
| Photoresistor (LDR) + 10 kΩ resistor | 1 | Ambient light (`Light1`) |
| 74HC4067 16-channel analog multiplexer breakout | 1 | Lets one ADC pin read all analog sensors |
| SparkFun Qwiic PHT MS8607 | 1 | Air temperature, humidity and pressure (I²C) |
| LEDs + 330 Ω resistors | 5 | Wi-Fi connected / Wi-Fi error / upload OK / upload failed / watering |
| 12 V DC peristaltic pump | 1 | Pumps water from the reservoir to the valve manifold |
| L298N dual H-bridge module | 1 | Switches the pump (one channel used) |
| 12 V normally-closed solenoid valves | 4 | One outlet per plant |
| 1N4007 diodes | 4 | Flyback protection, one across each valve coil |
| 8-channel 5 V relay board (opto-isolated) | 1 | K1-K4 valves, K5 12 V power switch |
| 12 V DC power supply, 2 A or more | 1 | Pump and valves |
| Inline fuse, 2 A, with holder | 1 | Protects the 12 V wiring |
| DC-DC step-down converter 12 V to 5 V, 1 A or more | 1 | Pico W and relay coils |
| Schottky diode (1N5817 or similar) | 1 | Lets USB and the 5 V supply be connected at the same time |
| 10 kΩ resistors | 6 | 1 pull-down on the L298N input, 5 pull-ups on the relay inputs, so nothing switches on during boot |
| Push-fit tees, elbows, clear tubing | - | Water manifold |
| Raspberry Pi 4 Model B (or any computer) | 1 | Receiver: HTTP to Kafka (not included) |

## Wiring diagram

![Wiring diagram of the v2 build](images/wiring-diagram.png)

Source: [`images/wiring-diagram.svg`](images/wiring-diagram.svg). The tables
below are the complete connection list.

## Power

```text
12 V supply ──fuse 2 A──┬── buck converter IN ── OUT 5 V ──┬── Schottky ── Pico VSYS (pin 39)
                        │                                  └── relay board JD-VCC
                        └── relay K5 COM
                            relay K5 NO ── "switched 12 V" ──┬── L298N +12V
                                                              └── K1-K4 COM (valve feed)
All grounds (supply, buck, Pico, relay board, L298N, sensors) are connected together.
```

- **Relay K5 is the master switch for water.** With K5 off, neither the pump
  nor any valve has power, whatever the other outputs do. The firmware only
  turns it on during a watering cycle (at most 15 s).
- The Pico's **3V3(OUT)** (pin 36) powers the low-current 3.3 V parts: the
  multiplexer, the soil probes, the LDR divider, the MS8607 and the relay
  board's input side. Together they draw well under the regulator's limit.
- The Schottky diode on VSYS (anode at the buck converter, cathode at VSYS)
  lets you plug in USB for programming while the 5 V supply is connected.
- Leave the L298N's 5 V regulator jumper fitted (it powers the module's own
  logic from 12 V) and leave its 5 V pin unconnected.

## Pico W pin map

| Pico pin | GPIO | Setting in `settings.py` | Connects to |
|---|---|---|---|
| 1 | GP0 | `valve_pin` of SoilH1 | Relay board IN1 (valve 1), plus 10 kΩ to 3V3 |
| 2 | GP1 | `valve_pin` of SoilH2 | Relay board IN2 (valve 2), plus 10 kΩ to 3V3 |
| 4 | GP2 | `valve_pin` of SoilH3 | Relay board IN3 (valve 3), plus 10 kΩ to 3V3 |
| 5 | GP3 | `valve_pin` of SoilH4 | Relay board IN4 (valve 4), plus 10 kΩ to 3V3 |
| 12 | GP9 | `POWER_RELAY_PIN` | Relay board IN5 (switched 12 V), plus 10 kΩ to 3V3 |
| 14 | GP10 | `LED_WIFI_CONNECTED_PIN` | LED via 330 Ω to GND |
| 15 | GP11 | `LED_WIFI_ERROR_PIN` | LED via 330 Ω to GND |
| 16 | GP12 | `LED_UPLOAD_FAILED_PIN` | LED via 330 Ω to GND |
| 17 | GP13 | `LED_UPLOAD_OK_PIN` | LED via 330 Ω to GND |
| 19 | GP14 | `LED_WATERING_PIN` | LED via 330 Ω to GND |
| 20 | GP15 | `PUMP_PIN` | L298N IN1, plus 10 kΩ to GND |
| 21 | GP16 | `PHT_SDA_PIN` | MS8607 SDA (Qwiic blue) |
| 22 | GP17 | `PHT_SCL_PIN` | MS8607 SCL (Qwiic yellow) |
| 24 | GP18 | `MUX_SELECT_PINS[0]` | 74HC4067 S0 |
| 25 | GP19 | `MUX_SELECT_PINS[1]` | 74HC4067 S1 |
| 26 | GP20 | `MUX_SELECT_PINS[2]` | 74HC4067 S2 |
| 27 | GP21 | `MUX_SELECT_PINS[3]` | 74HC4067 S3 |
| 34 | GP28 / ADC2 | `MUX_SIGNAL_PIN` | 74HC4067 SIG (Z) |
| 36 | 3V3(OUT) | | 3.3 V rail for sensors, mux, MS8607, relay board VCC |
| 39 | VSYS | | 5 V from the buck converter, through the Schottky diode |
| 38 (and others) | GND | | Common ground |

GP4 and GP5 are free (v1 used GP4 for a fifth plant).

## Relay board

| Relay board pin | Connects to |
|---|---|
| VCC (input header) | Pico 3V3(OUT) |
| GND | Common ground |
| IN1-IN4 | GP0-GP3 (valves for SoilH1-SoilH4), each with 10 kΩ to 3V3 |
| IN5 | GP9 (switched 12 V), with 10 kΩ to 3V3 |
| IN6-IN8 | not connected (spare) |
| JD-VCC | 5 V from the buck converter. **Remove the JD-VCC-VCC jumper.** |

With the jumper removed, the input side runs at 3.3 V like the Pico, so a
3.3 V HIGH reliably turns a relay off and LOW turns it on. These boards are
**active-low** (`RELAY_ACTIVE_LOW = True`); if yours switches on HIGH, set it
to `False`.

The 10 kΩ pull-ups hold every relay off while the Pico boots (the RP2040's
pins start as inputs with weak pull-downs, which pull an active-low input the
wrong way). The firmware then drives each pin to its OFF level as soon as it
starts. Relay boards differ in how much input current they need: if a relay
does not switch reliably from a 3.3 V pin, drive its input with a small NPN
transistor instead.

| Relay | COM | NO | Load |
|---|---|---|---|
| K1-K4 | switched 12 V | valve 1-4 (+) | valve (-) to GND, 1N4007 across the coil (stripe to +) |
| K5 | 12 V after the fuse | switched 12 V bus | L298N +12V and K1-K4 COM |

## Pump (L298N)

| L298N pin | Connects to |
|---|---|
| +12V | switched 12 V (after K5) |
| GND | Common ground |
| 5V | not connected (5 V regulator jumper fitted) |
| ENA | jumper fitted (channel A always enabled) |
| IN1 | GP15, plus 10 kΩ to GND |
| IN2 | GND |
| OUT1 / OUT2 | pump + / pump - (swap if it pumps backwards) |

The pump runs while GP15 is HIGH **and** K5 is on. The firmware opens the
valve first, then K5, then the pump, and stops the pump first.

## Sensors

| Part | Pin | Connects to |
|---|---|---|
| 74HC4067 | VCC / GND | 3V3(OUT) / GND |
| | EN | GND (active-low enable) |
| | S0-S3 | GP18-GP21 |
| | SIG | GP28 |
| | C0-C3 | soil probes SoilH1-SoilH4 (AOUT) |
| | C5 | LDR divider midpoint (`Light1`) |
| | C4, C6-C15 | free |
| Soil probe x4 | VCC / GND | 3V3(OUT) / GND |
| LDR divider | | 3V3 - LDR - midpoint - 10 kΩ - GND |
| MS8607 (Qwiic) | 3.3V / GND / SDA / SCL | 3V3(OUT) / GND / GP16 / GP17 |

Keep every analog signal within 0-3.3 V. Power the probes from 3.3 V and
measure each probe's output in dry air before connecting it: v1.2 probes with
a TLC555 timer and an onboard regulator stay well below 3.3 V, but some
unregulated variants with an NE555 output more than the Pico's ADC tolerates.

## Sensor breadboard and the earlier wall rig

| | |
|---|---|
| ![A Pico W and an MS8607 breakout on a breadboard with four LEDs and resistors](images/sensor-breadboard.jpg) | ![Pump and L298N driver wired to a breadboard and a Raspberry Pi 4B](images/wall-rig.jpg) |
| Sensor breadboard. | Earlier wall rig with the Raspberry Pi 4B. |
| ![A Pico W on a wooden post with jumper wires running toward the pots](images/sensor-node.jpg) | ![Capacitive soil moisture sensor with a SOIL H3 tag](images/soil-probe.jpg) |
| Sensor node beside the pots. | Capacitive probe, tagged Soil H3. |

## Thresholds

| Plant | `low_threshold` | `high_threshold` (watering stops here) |
|---|---|---|
| SoilH1 | 61 % | 87 % |
| SoilH2 | 67 % | 74 % |
| SoilH3 | 61 % | 74 % |
| SoilH4 | 67 % | 80 % |

`low_threshold` is not used by the firmware (see
[known-issues.md](known-issues.md)).

## First power-up checklist

1. **No 12 V, no pump, no valves.** Power the Pico over USB and open the REPL
   (`mpremote repl`). Check the log: Wi-Fi, clock, readings, `MS8607 found`.
2. **Relays without loads.** Connect the buck converter (5 V) but leave the
   12 V side of the relays unconnected. At boot no relay may click. Send
   `WATER SoilH1`: relays K1 and K5 click on, and off again after at most 15 s.
3. **Pump without valves.** Connect 12 V and the pump, with its outlet in the
   reservoir. Send a command and check the pump runs for at most 15 s.
4. **Everything.** Connect the valves and run one plant at a time.

## Calibrating the sensors

All four soil sensors share `SOIL_CALIBRATION = {"dry": 60000, "wet": 17000}`.
Capacitive sensors vary from unit to unit, so per-sensor calibration gives
better readings:

1. In `firmware/main.py`, uncomment `print_readings_loop("SoilH1", 10)` and
   watch the REPL.
2. Note the **raw mean** with the sensor in dry air (or completely dry soil):
   use it as `dry`.
3. Note the **raw mean** with the sensor in water up to its marked line (or
   fully saturated soil): use it as `wet`.
4. Repeat per sensor and give each entry in `SENSORS` its own `calibration`.

For the photoresistor, do the same with `dark` (covered) and `bright` (strong
light). The current values are examples. The calibration values in v1 were
measured with the probes on the original wiring; re-check them if you power
the probes from 3.3 V.
