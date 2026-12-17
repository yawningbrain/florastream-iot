import asyncio
import time

import pytest

from command_server import USAGE, handle_command, reply_to
from watering import WateringController, effective_timeout

PLANT = {"name": "SoilH1", "valve_pin": 0, "high_threshold": 80, "units": "%"}
LIGHT = {"name": "Light1", "valve_pin": None, "high_threshold": None, "units": "%"}


class FakeOutputs:
    def __init__(self):
        self.on = False
        self.events = []

    def start(self, plant):
        self.on = True
        self.events.append(("start", plant))

    def stop_all(self):
        self.on = False
        self.events.append(("stop",))


def make(read_moisture, timeout_s=15, check_s=0.01):
    outputs = FakeOutputs()
    controller = WateringController(outputs, read_moisture, timeout_s, check_s, log=lambda *_: None)
    return controller, outputs


def run(coro):
    return asyncio.run(coro)


def test_timeout_is_capped_at_15_seconds():
    assert effective_timeout(15) == 15
    assert effective_timeout(5) == 5
    assert effective_timeout(60) == 15
    assert effective_timeout(0) == 15
    assert effective_timeout(None) == 15


def test_stops_when_threshold_reached():
    values = iter([50, 70, 85])

    async def read(_):
        return next(values)

    controller, outputs = make(read)
    run(controller.run_cycle(PLANT))
    assert outputs.events == [("start", "SoilH1"), ("stop",)]
    assert not controller.is_busy


def test_stops_at_time_limit_when_soil_never_gets_wet():
    async def read(_):
        await asyncio.sleep(0)
        return 10

    controller, outputs = make(read, timeout_s=0.2)
    started = time.monotonic()
    run(controller.run_cycle(PLANT))
    assert time.monotonic() - started < 0.5
    assert outputs.on is False
    assert not controller.is_busy


def test_outputs_off_after_sensor_error():
    async def read(_):
        raise OSError("sensor unplugged")

    controller, outputs = make(read)
    run(controller.run_cycle(PLANT))
    assert outputs.on is False
    assert not controller.is_busy


def test_outputs_off_when_cancelled():
    async def read(_):
        await asyncio.sleep(10)
        return 0

    async def scenario():
        controller, outputs = make(read)
        task = asyncio.create_task(controller.run_cycle(PLANT))
        await asyncio.sleep(0.05)
        assert outputs.on
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return outputs

    assert run(scenario()).on is False


def test_second_cycle_is_refused_while_running():
    async def read(_):
        await asyncio.sleep(0.05)
        return 0

    async def scenario():
        controller, outputs = make(read, timeout_s=0.2)
        ok_first, _ = controller.start(PLANT)
        ok_second, reason = controller.start(PLANT)
        await asyncio.sleep(0.4)
        return ok_first, ok_second, reason, controller, outputs

    ok_first, ok_second, reason, controller, outputs = run(scenario())
    assert ok_first and not ok_second
    assert "in progress" in reason
    assert outputs.events.count(("start", "SoilH1")) == 1
    assert not controller.is_busy and not outputs.on


def test_commands():
    sensors = {"SoilH1": PLANT, "Light1": LIGHT}

    async def read(_):
        return 100

    async def scenario():
        controller, _ = make(read)
        replies = [
            handle_command("hello", sensors.get, controller),
            handle_command("WATER Nope", sensors.get, controller),
            handle_command("WATER Light1", sensors.get, controller),
            handle_command("water SoilH1", sensors.get, controller),
            handle_command("WATER SoilH1", sensors.get, controller),
        ]
        await asyncio.sleep(0.05)
        return replies

    replies = run(scenario())
    assert replies[0].startswith("ERROR: Invalid command format")
    assert replies[1] == "ERROR: Invalid plant name 'Nope'."
    assert replies[2].startswith("ERROR: Cannot water Light1")
    assert replies[3] == "SUCCESS: Watering Plant SoilH1 initiated."
    assert replies[4].startswith("ERROR: Cannot water SoilH1: watering SoilH1 in progress")


def test_garbage_bytes_get_usage_reply():
    controller, outputs = make(lambda _: None)
    assert reply_to(b"\xff\xfe", {}.get, controller) == USAGE
    assert not controller.is_busy and outputs.events == []
