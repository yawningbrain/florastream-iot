# FloraStream - watering cycles
#
# A cycle opens the plant's valve, switches on the 12 V power relay and the
# pump, re-checks the soil moisture every WATERING_CHECK_INTERVAL_S and stops
# when the plant's high_threshold is reached. Safety rules:
#
# - A cycle never runs longer than the configured timeout, which is capped at
#   HARD_LIMIT_S. The moisture reading yields between samples, so the timeout
#   is enforced within a few milliseconds.
# - Every exit path (target reached, timeout, error, cancellation) switches
#   all watering outputs off.
# - Only one cycle runs at a time; start() refuses a second one.
#
# Hardware access is passed in (outputs, read_moisture), so this module also
# runs on regular Python for the tests.

try:
    import asyncio
except ImportError:  # Older MicroPython builds
    import uasyncio as asyncio

HARD_LIMIT_S = 15  # Absolute maximum for one cycle, whatever the settings say


def effective_timeout(configured_s, hard_limit_s=HARD_LIMIT_S):
    """The configured timeout, capped to the hard limit (invalid -> limit)."""
    if configured_s is None or configured_s <= 0 or configured_s > hard_limit_s:
        return hard_limit_s
    return configured_s


class WateringController:
    """Runs at most one watering cycle at a time."""

    def __init__(self, outputs, read_moisture, timeout_s, check_interval_s, log=print):
        """
        outputs        object with start(plant_name) and stop_all()
        read_moisture  async function(sensor) -> mean moisture in %
        """
        self.outputs = outputs
        self.read_moisture = read_moisture
        self.timeout_s = effective_timeout(timeout_s)
        self.check_interval_s = check_interval_s
        self.log = log
        self.active_plant = None
        if self.timeout_s != timeout_s:
            log("Watering timeout {} s capped to {} s".format(timeout_s, self.timeout_s))

    @property
    def is_busy(self):
        return self.active_plant is not None

    def start(self, sensor):
        """Start a cycle in the background. Returns (ok, message)."""
        if sensor.get("valve_pin") is None or sensor.get("high_threshold") is None:
            return False, "{} cannot be watered".format(sensor["name"])
        if self.is_busy:
            return False, "watering {} in progress".format(self.active_plant)
        # Claim the controller before the task starts, so a second command
        # arriving in the meantime is refused.
        self.active_plant = sensor["name"]
        asyncio.create_task(self.run_cycle(sensor))
        return True, "watering {} started".format(sensor["name"])

    async def run_cycle(self, sensor):
        """One complete cycle. Outputs are always off when this returns."""
        name = sensor["name"]
        self.active_plant = name
        try:
            self.log("Starting watering for {} (max {} s)...".format(name, self.timeout_s))
            self.outputs.start(name)
            await asyncio.wait_for(self._water_until_moist(sensor), self.timeout_s)
            self.log("Threshold reached for {}. Stopping watering.".format(name))
        except asyncio.TimeoutError:
            self.log("Watering {} stopped after the {} s limit.".format(name, self.timeout_s))
        except Exception as error:
            self.log("Error while watering {}: {}".format(name, error))
        finally:
            self.outputs.stop_all()
            self.active_plant = None
            self.log("Watering outputs off.")

    async def _water_until_moist(self, sensor):
        while True:
            moisture = await self.read_moisture(sensor)
            self.log("{}: {:.2f} {}".format(sensor["name"], moisture, sensor["units"]))
            if moisture >= sensor["high_threshold"]:
                return
            await asyncio.sleep(self.check_interval_s)
