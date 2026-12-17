# Hardware

The pin map on this page comes from [`firmware/settings.py`](../firmware/settings.py).
The parts list and the wiring diagram are based on the build photos. Values
that cannot be read from the photos (supply voltages, resistor values, relay
polarity) are marked as such: check them against your own build before
powering anything.

![Overhead view of the watering board: pump, tubing to four solenoid valves, relay board and motor driver](images/watering-board.jpg)

## Parts

| Part | Qty | Used for |
|---|---|---|
| Raspberry Pi Pico W | 1 per node | Runs the firmware, Wi-Fi |
| Capacitive Soil Moisture Sensor v1.2 | 5 | Soil moisture of `SoilH1` to `SoilH5` |
| Photoresistor (LDR) + resistor | 1 | Ambient light (`Light1`) |
| 74HC4067 16-channel analog multiplexer | 1 | Lets one ADC pin read all analog sensors |
| SparkFun Qwiic PHT MS8607 | 1 | Temperature, humidity and pressure over I²C (not read by this firmware, see below) |
| LEDs + resistors | 5 | Wi-Fi connected / Wi-Fi error / upload OK / upload failed / watering |
| 12 V DC pump | 1 | Feeds the valve manifold |
| 12 V solenoid valves | 4 visible | One outlet per plant |
| 8-channel relay board (5 V coils) | 1 | Switches the valves |
| L298N dual H-bridge motor driver | 1 | Drives the pump |
| DC-DC step-down converters | 2 | 5 V and 3.3 V rails from the 12 V supply (to be confirmed) |
| Push-fit tees, elbows and clear tubing | - | Water manifold |
| Raspberry Pi 4 Model B | 1 | Receiver: HTTP to Kafka (code not included) |

## Wiring diagram

![Wiring diagram: DC distribution, analog inputs through the 74HC4067, watering outputs through relays and the L298N, PHT node and status LEDs](images/wiring-diagram.png)

Solid lines are assignments from the firmware. Dashed lines are leads visible
in the photos. Dotted lines are inferred and must be verified. The diagram
shows functional connections, not a construction schematic. Source:
[`images/wiring-diagram.svg`](images/wiring-diagram.svg).

| Sensor breadboard | Wall rig with the Raspberry Pi 4B |
|---|---|
| ![A Pico W and an MS8607 breakout on a breadboard with four LEDs and resistors](images/sensor-breadboard.jpg) | ![Pump and L298N driver wired to a breadboard and a Raspberry Pi 4B](images/wall-rig.jpg) |
| ![A Pico W on a wooden post with jumper wires running toward the pots](images/sensor-node.jpg) | ![Capacitive soil moisture sensor with a SOIL H3 tag](images/soil-probe.jpg) |

## Pin map

GPIO numbers as used in the code, with the Pico W's physical pin number.

### Multiplexer (74HC4067)

| 74HC4067 pin | Setting | Pico W GPIO | Physical pin |
|---|---|---|---|
| S0 | `MUX_SELECT_PINS[0]` | GP18 | 24 |
| S1 | `MUX_SELECT_PINS[1]` | GP19 | 25 |
| S2 | `MUX_SELECT_PINS[2]` | GP20 | 26 |
| S3 | `MUX_SELECT_PINS[3]` | GP21 | 27 |
| Z / SIG (common) | `MUX_SIGNAL_PIN` | GP28 (ADC2) | 34 |

`S0` is the least significant bit of the channel number. The code never
drives the multiplexer's enable pin; on the 74HC4067 it is active-low, so it
has to be tied to GND.

### Sensors on multiplexer channels

| Mux channel | Sensor | Kind |
|---|---|---|
| C0 | SoilH1 | soil |
| C1 | SoilH2 | soil |
| C2 | SoilH3 | soil |
| C3 | SoilH4 | soil |
| C4 | SoilH5 | soil |
| C5 | Light1 | light |
| C6 to C15 | free | add entries to `SENSORS` |

The Pico's ADC tolerates at most 3.3 V, so every signal reaching the
multiplexer must stay within 0-3.3 V.

### Status LEDs

| Setting | GPIO | Physical pin | Behaviour |
|---|---|---|---|
| `LED_WIFI_CONNECTED_PIN` | GP10 | 14 | On once Wi-Fi is connected |
| `LED_WIFI_ERROR_PIN` | GP11 | 15 | On / blinking while the Wi-Fi connection fails |
| `LED_UPLOAD_FAILED_PIN` | GP12 | 16 | Blinks 3x when an upload fails |
| `LED_UPLOAD_OK_PIN` | GP13 | 17 | Blinks 3x after a successful upload |
| `LED_WATERING_PIN` | GP14 | 19 | On during a watering cycle |

### Watering outputs

| Setting | GPIO | Physical pin | Behaviour |
|---|---|---|---|
| `PUMP_PIN` | GP15 | 20 | HIGH during any watering cycle |
| `RELAY_PIN` | GP9 | 12 | HIGH during any watering cycle |
| `valve_pin` of SoilH1 | GP0 | 1 | HIGH while SoilH1 is watered |
| `valve_pin` of SoilH2 | GP1 | 2 | HIGH while SoilH2 is watered |
| `valve_pin` of SoilH3 | GP2 | 4 | HIGH while SoilH3 is watered |
| `valve_pin` of SoilH4 | GP3 | 5 | HIGH while SoilH4 is watered |
| `valve_pin` of SoilH5 | GP4 | 6 | HIGH while SoilH5 is watered |

All outputs are driven LOW at boot, at the end of every watering cycle and
when the program stops. A cycle lasts at most 15 s.

A GPIO can only source a few milliamps at 3.3 V. Never connect a pump or a
valve directly to a GPIO: use the relay board or the motor driver in between,
check that their inputs accept 3.3 V logic, and check whether they switch on
HIGH or on LOW (many relay boards are active-low, which would invert the
behaviour above). Test with the loads disconnected first.

## Thresholds

| Plant | `low_threshold` | `high_threshold` (watering stops here) |
|---|---|---|
| SoilH1 | 61 % | 87 % |
| SoilH2 | 67 % | 74 % |
| SoilH3 | 61 % | 74 % |
| SoilH4 | 67 % | 80 % |
| SoilH5 | 67 % | 80 % |

`low_threshold` is not used by the firmware (see
[known-issues.md](known-issues.md)).

## Calibrating the sensors

All five soil sensors share `SOIL_CALIBRATION = {"dry": 60000, "wet": 17000}`.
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
light). The current values are examples.

## The MS8607 sensor

The build includes a SparkFun Qwiic PHT MS8607 (temperature, humidity,
pressure), and the dashboard shows those values. The firmware in this
repository does not read it.
