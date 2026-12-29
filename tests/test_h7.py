import asyncio
import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import bench
import patch_firmware

PROFILE = json.loads((ROOT / "bench/curves/01-low-70.json").read_text())
FIRMWARE = os.environ.get("H7_FIRMWARE")


class MemoryJournal:
    def __init__(self):
        self.events = []

    def record(self, kind, **values):
        self.events.append((kind, values))


class FakeSocket:
    def __init__(self, notifications=True):
        self.queue = asyncio.Queue()
        self.commands = []
        self.notifications = notifications
        self.heater = 0
        self.fan = 50

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self.queue.get()

    async def send(self, raw):
        request = json.loads(raw)
        self.commands.append(request)
        command = request["command"]
        if command == "getData":
            if self.notifications:
                await self.queue.put(
                    json.dumps({"data": {"BT": 32, "ET": 33, "status": "Connected"}})
                )
            data = {"BT": 32, "ET": 33, "heater": self.heater, "fan": self.fan}
            await self.queue.put(
                json.dumps({"id": request["id"], "status": "success", "data": data})
            )
        else:
            await self.queue.put(json.dumps({"id": request["id"], "status": "accepted"}))


@pytest.mark.asyncio
async def test_monitor_only_requests_data():
    socket = FakeSocket()
    session = bench.Session(socket, MemoryJournal())
    reader = asyncio.create_task(session.receive())
    try:
        await bench.monitor(session, 0.01)
        assert {c["command"] for c in socket.commands} == {"getData"}
    finally:
        reader.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await reader


@pytest.mark.asyncio
async def test_cached_reply_does_not_establish_fresh_ble_telemetry():
    session = bench.Session(FakeSocket(notifications=False), MemoryJournal())
    reader = asyncio.create_task(session.receive())
    try:
        await session.request("getData")
        with pytest.raises(RuntimeError, match="Fresh connected"):
            session.fresh()
    finally:
        reader.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await reader


@pytest.mark.asyncio
async def test_command_acceptance_is_not_hardware_echo():
    socket = FakeSocket()
    session = bench.Session(socket, MemoryJournal())
    reader = asyncio.create_task(session.receive())
    try:
        await session.request("setHeater", 0)
        socket.heater = 20
        with pytest.raises(TimeoutError, match="hardware state"):
            await session.wait_for(lambda sample: sample["heater"] == 0, timeout=0.01)
    finally:
        reader.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await reader


def profile():
    return dict(
        PROFILE,
        duration_s=0.01,
        knots=[[0, 32], [0.01, 32]],
        fan=50,
        interval_s=1.2,
        start_bt_max=45,
        telemetry_timeout_s=3,
        cool_bt=45,
        cooldown_timeout_s=0.1,
    )


class FakeSession:
    def __init__(self, failure=None, hot=False, cancel=False):
        self.journal = MemoryJournal()
        self.commands = []
        self.sample = {"bt": 32, "et": 33, "heater": 0, "fan": 50}
        self.failure = failure
        self.hot = hot
        self.cancel = cancel

    async def request(self, command, value=None):
        self.commands.append((command, value))
        if command == self.failure:
            raise ConnectionError("simulated link failure")
        if command == "setHeater":
            self.sample["heater"] = value
            self.sample["bt"] = 32
        if command == "setFan":
            self.sample["fan"] = value
        if command == "pidOn" and self.hot:
            self.sample["bt"] = 90
        if command == "setPID" and self.cancel:
            raise asyncio.CancelledError()
        return {"status": "accepted"}

    async def wait_for(self, predicate, timeout=12):
        assert predicate(self.sample)
        return self.sample.copy()

    def fresh(self, max_age=3):
        return self.sample.copy()


@pytest.mark.asyncio
async def test_short_profile_stops_heat_before_fan():
    session = FakeSession()
    await bench.run_profile(session, profile())
    assert ("setPID", 32.0) in session.commands
    stop = session.commands.index(("pidOff", None), 1)
    assert session.commands[stop : stop + 3] == [("pidOff", None), ("setHeater", 0), ("setFan", 50)]
    assert session.commands[-1] == ("setFan", 0)
    assert any(kind == "shutdown_confirmed" for kind, _ in session.journal.events)


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
async def test_abort_or_cancel_still_shuts_down(cancel):
    session = FakeSession(hot=not cancel, cancel=cancel)
    error = asyncio.CancelledError if cancel else RuntimeError
    with pytest.raises(error):
        await bench.run_profile(session, profile())
    assert session.commands[-1] == ("setFan", 0)
    assert any(kind == "profile_aborted" for kind, _ in session.journal.events)
    assert any(kind == "shutdown_confirmed" for kind, _ in session.journal.events)


@pytest.mark.asyncio
async def test_failed_pid_off_still_attempts_manual_heat_off():
    session = FakeSession(failure="pidOff")
    with pytest.raises(RuntimeError, match="not both acknowledged"):
        await bench.shut_down(session, profile())
    assert session.commands == [("pidOff", None), ("setHeater", 0)]
    assert ("setFan", 0) not in session.commands


@pytest.mark.parametrize(
    "key,value", [("bt", 85), ("et", 115), ("heater", 91), ("fan", 29), ("bt", -1)]
)
def test_guard_rejects_unsafe_sample(key, value):
    sample = {"bt": 32, "et": 33, "heater": 0, "fan": 50}
    sample[key] = value
    with pytest.raises(RuntimeError):
        bench.guard(sample, profile())


@pytest.mark.skipif(not FIRMWARE, reason="set H7_FIRMWARE to your original .bin")
def test_patch_deterministic_and_original_untouched():
    source = Path(FIRMWARE).read_bytes()
    before = hashlib.sha256(source).hexdigest()
    candidate, manifest = patch_firmware.build(source)
    assert patch_firmware.build(source)[0] == candidate
    assert hashlib.sha256(Path(FIRMWARE).read_bytes()).hexdigest() == before
    assert manifest["changed_byte_count"] == 45
    assert manifest["patched_sha256"] == patch_firmware.PATCHED_SHA256
    patch_firmware.image_layout(candidate)
    corrupted = bytearray(candidate)
    corrupted[100] ^= 1
    with pytest.raises(ValueError):
        patch_firmware.image_layout(corrupted)
    with pytest.raises(ValueError, match="fingerprint"):
        patch_firmware.build(bytes(corrupted))


def test_precision_removes_integer_millivolt_steps():
    original = patch_firmware.temperature
    assert original(484000, original=True) == original(484999, original=True)
    assert 0 < original(484250, original=False) - original(484000, original=False) < 0.28
    assert 2048000 * 1000 < 2**31


def test_profile_validates():
    bench.validate_profile(PROFILE)
    assert bench.target_at(PROFILE["knots"], PROFILE["duration_s"]) == PROFILE["knots"][-1][1]


def test_unknown_firmware_is_refused():
    with pytest.raises(ValueError, match="fingerprint"):
        patch_firmware.build(b"not the analyzed firmware")


def test_stale_notification_rejected():
    session = bench.Session(FakeSocket(), MemoryJournal())
    session.connected = True
    session.sample = {"bt": 32, "et": 33, "heater": 0, "fan": 50}
    session.notification_at = time.monotonic() - 4
    with pytest.raises(RuntimeError, match="Fresh connected"):
        session.fresh()


@pytest.mark.asyncio
async def test_observation_bridge_blocks_heartbeat_and_control_writes():
    class Machine:
        async def send_command(self, client, command):
            raise AssertionError("Physical write attempted")

    journal = MemoryJournal()
    machine = bench.traced_machine(Machine, journal, False)
    for command in ("IO3,50", "PID,on", "OT1,100"):
        assert await machine.send_command(None, command) is False
    assert [kind for kind, _ in journal.events] == ["ble_write_blocked"] * 3


@pytest.mark.asyncio
async def test_cooling_timeout_keeps_fan_running():
    class HotSession(FakeSession):
        async def request(self, command, value=None):
            result = await super().request(command, value)
            self.sample["bt"] = 70
            return result

    session = HotSession()
    with pytest.raises(TimeoutError, match="fan was left on"):
        await bench.shut_down(session, profile())
    assert session.sample["heater"] == 0
    assert session.sample["fan"] == 50
    assert ("setFan", 0) not in session.commands
