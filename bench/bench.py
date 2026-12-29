import argparse
import asyncio
import contextlib
import json
import logging
import math
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import websockets

HERE = Path(__file__).resolve().parent
DEFAULT_BRIDGE = HERE.parents[1] / "artisan-hamid-h7"


def target_at(knots: list[list[float]], elapsed: float) -> float:
    if elapsed <= knots[0][0]:
        return float(knots[0][1])
    for (t0, c0), (t1, c1) in zip(knots, knots[1:], strict=False):
        if elapsed <= t1:
            return c0 + (c1 - c0) * (elapsed - t0) / (t1 - t0)
    return float(knots[-1][1])


class Journal:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.file = path.open("a", buffering=1)

    def record(self, kind: str, **values) -> None:
        self.file.write(
            json.dumps(
                {
                    "utc": datetime.now(timezone.utc).isoformat(),
                    "wall_s": time.time(),
                    "kind": kind,
                    **values,
                }
            )
            + "\n"
        )


class Session:
    def __init__(self, socket, journal: Journal):
        self.socket = socket
        self.journal = journal
        self.pending = {}
        self.sequence = 0
        self.sample = None
        self.notification_at = 0.0
        self.connected = False
        self.failure = None

    async def receive(self) -> None:
        try:
            async for raw in self.socket:
                message = json.loads(raw)
                self.journal.record("received", message=message)
                request_id = message.get("id")
                if request_id in self.pending and not self.pending[request_id].done():
                    self.pending[request_id].set_result(message)
                data = message.get("data")
                if not isinstance(data, dict) or "BT" not in data or "ET" not in data:
                    continue
                bt, et = float(data["BT"]), float(data["ET"])
                if not math.isfinite(bt) or not math.isfinite(et):
                    raise ValueError("Non-finite temperature telemetry")
                if "status" in data:
                    self.connected = data["status"] == "Connected"
                    self.notification_at = time.monotonic()
                previous = self.sample or {}
                sample = {
                    "bt": bt,
                    "et": et,
                    "heater": data.get("heater", previous.get("heater")),
                    "fan": data.get("fan", previous.get("fan")),
                }
                for key in ("heater", "fan"):
                    if sample[key] is not None:
                        value = float(sample[key])
                        if not math.isfinite(value) or not 0 <= value <= 100:
                            raise ValueError(f"Invalid {key} telemetry")
                        sample[key] = value
                self.sample = sample
        except Exception as error:
            self.failure = str(error)
        finally:
            self.connected = False
            self.failure = self.failure or "WebSocket closed"
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(ConnectionError(self.failure))

    async def request(self, command: str, value=None) -> dict:
        self.sequence += 1
        request_id = f"bench-{self.sequence}"
        message = {"id": request_id, "command": command}
        if value is not None:
            message["value"] = value
        future = asyncio.get_running_loop().create_future()
        self.pending[request_id] = future
        try:
            self.journal.record("requested", message=message)
            await self.socket.send(json.dumps(message))
            response = await asyncio.wait_for(future, 8)
            if response.get("status") not in ("success", "accepted"):
                raise RuntimeError(response.get("message", "Bridge rejected the command"))
            return response
        finally:
            self.pending.pop(request_id, None)

    def fresh(self, max_age: float = 3) -> dict:
        if self.failure:
            raise ConnectionError(self.failure)
        if not self.connected or time.monotonic() - self.notification_at > max_age:
            raise RuntimeError("Fresh connected BLE telemetry is missing")
        if self.sample is None or self.sample["heater"] is None or self.sample["fan"] is None:
            raise RuntimeError("Heater/fan telemetry is missing")
        return self.sample

    async def wait_for(self, predicate, timeout: float = 12) -> dict:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            await self.request("getData")
            with contextlib.suppress(RuntimeError):
                sample = self.fresh()
                if predicate(sample):
                    return sample
            await asyncio.sleep(0.25)
        raise TimeoutError("Requested hardware state was not confirmed by fresh telemetry")


def guard(sample: dict, profile: dict) -> None:
    if sample["bt"] < 0 or sample["et"] < 0:
        raise RuntimeError("Probe temperature is out of the bench range")
    if sample["bt"] >= profile["bt_limit"] or sample["et"] >= profile["et_limit"]:
        raise RuntimeError("Bench temperature cutoff reached")
    if sample["heater"] > profile["heater_limit"]:
        raise RuntimeError("Bench heater-output cutoff reached")
    if sample["fan"] < 30:
        raise RuntimeError("Fan telemetry fell below 30")


def validate_profile(profile: dict) -> None:
    knots = profile.get("knots", [])
    if len(knots) < 2 or knots[0][0] != 0:
        raise ValueError("A bench profile must have at least two knots and start at zero seconds")
    if any(not math.isfinite(float(x)) for pair in knots for x in pair):
        raise ValueError("Non-finite profile value")
    if any(b[0] <= a[0] or b[1] < a[1] for a, b in zip(knots, knots[1:], strict=False)):
        raise ValueError("Bench targets must have increasing times and must not cool under PID")
    if not 0 < profile["duration_s"] <= 600 or profile["duration_s"] != knots[-1][0]:
        raise ValueError("Bench duration must match the last knot and be at most ten minutes")
    if not 30 <= profile["fan"] <= 80 or not 1.1 <= profile["interval_s"] <= 3:
        raise ValueError("Fan or command interval is outside the bench range")
    if not 0 < knots[0][1] <= 45 or not knots[-1][1] <= 190:
        raise ValueError("Bench target is outside the permitted temperature range")
    if (
        not knots[-1][1] < profile["bt_limit"] <= 205
        or not profile["bt_limit"] <= profile["et_limit"] <= 220
    ):
        raise ValueError("Invalid temperature cutoffs")
    if not 0 < profile["heater_limit"] <= 90:
        raise ValueError("Invalid heater-output cutoff")
    if not 0 < profile["telemetry_timeout_s"] <= 3 or not 0 < profile["start_bt_max"] <= 45:
        raise ValueError("Invalid freshness or starting-temperature limit")
    if not 0 < profile["cool_bt"] <= 45 or not 0 < profile["cooldown_timeout_s"] <= 300:
        raise ValueError("Invalid cooling limits")


async def shut_down(session: Session, profile: dict) -> None:
    session.journal.record("shutdown_started")
    errors = []
    for command, value in (("pidOff", None), ("setHeater", 0)):
        try:
            await session.request(command, value)
        except Exception as error:
            errors.append(str(error))
    if errors:
        raise RuntimeError("Stop commands were not both acknowledged: " + "; ".join(errors))
    await session.wait_for(lambda sample: sample["heater"] == 0)
    await session.request("setFan", profile["fan"])
    await session.wait_for(lambda sample: sample["fan"] == profile["fan"] and sample["heater"] == 0)
    print("Heater off confirmed; fan remains on for cooling.", flush=True)
    deadline = time.monotonic() + profile["cooldown_timeout_s"]
    while time.monotonic() < deadline:
        await session.request("getData")
        sample = session.fresh()
        if sample["heater"] != 0:
            raise RuntimeError("Heater output returned during cooling; use the physical controls")
        if sample["bt"] <= profile["cool_bt"] and sample["et"] <= 60:
            await session.request("setFan", 0)
            await session.wait_for(lambda value: value["fan"] == 0 and value["heater"] == 0)
            session.journal.record("shutdown_confirmed", sample=sample)
            print("Cooling complete; heater and fan off confirmed.", flush=True)
            return
        if sample["fan"] < 30:
            raise RuntimeError("Cooling airflow lost; use the physical controls")
        await asyncio.sleep(1)
    raise TimeoutError("Cooling is unfinished; fan was left on")


async def run_profile(session: Session, profile: dict) -> None:
    validate_profile(profile)
    sample = await session.wait_for(lambda value: True)
    if max(sample["bt"], sample["et"]) > profile["start_bt_max"] or sample["heater"] != 0:
        raise RuntimeError("Start from a cool roaster with heater output zero")
    armed = False
    results = []
    try:
        armed = True
        await session.request("pidOff")
        await session.request("setHeater", 0)
        await session.request("setFan", profile["fan"])
        await session.wait_for(
            lambda value: value["heater"] == 0 and value["fan"] == profile["fan"]
        )
        await session.request("pidOn")
        started = time.monotonic()
        session.journal.record("profile_started", profile=profile)
        while True:
            elapsed = time.monotonic() - started
            if elapsed >= profile["duration_s"]:
                break
            await session.request("getData")
            sample = session.fresh(profile["telemetry_timeout_s"])
            guard(sample, profile)
            target = target_at(profile["knots"], elapsed)
            await session.request("setPID", round(target, 3))
            result = dict(sample, elapsed_s=elapsed, target=target, error=target - sample["bt"])
            results.append(result)
            session.journal.record("sample", **result)
            print(
                f"{elapsed:6.1f}s target={target:6.2f} BT={sample['bt']:6.2f} ET={sample['et']:6.2f} "
                f"heater={sample['heater']:4.0f} fan={sample['fan']:3.0f}",
                flush=True,
            )
            await asyncio.sleep(profile["interval_s"])
        session.journal.record("profile_completed")
    except BaseException as error:
        session.journal.record("profile_aborted", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        if armed:
            try:
                await shut_down(session, profile)
            except Exception as error:
                session.journal.record("shutdown_unconfirmed", error=str(error))
                print(
                    f"STOP NOT CONFIRMED: {error}. Use the roaster's physical controls.", flush=True
                )
                raise
    if results:
        summary = {
            "samples": len(results),
            "max_abs_tracking_error_c": max(abs(v["error"]) for v in results),
            "peak_bt_c": max(v["bt"] for v in results),
            "peak_et_c": max(v["et"] for v in results),
            "peak_heater": max(v["heater"] for v in results),
        }
        final_hold_start = next(
            (
                a[0]
                for a, b in reversed(
                    list(zip(profile["knots"], profile["knots"][1:], strict=False))
                )
                if a[1] == b[1]
            ),
            profile["duration_s"],
        )
        hold = [
            v
            for v in results
            if v["elapsed_s"] >= max(final_hold_start, profile["duration_s"] - 60)
        ]
        if len(hold) > 1:
            summary.update(
                hold_bt_std_c=statistics.pstdev(v["bt"] for v in hold),
                hold_heater_std=statistics.pstdev(v["heater"] for v in hold),
            )
        session.journal.record("summary", **summary)
        print(json.dumps(summary, indent=2), flush=True)


async def monitor(session: Session, duration: float) -> None:
    deadline = time.monotonic() + duration
    next_print = 0.0
    while time.monotonic() < deadline:
        await session.request("getData")
        if time.monotonic() >= next_print:
            try:
                sample = session.fresh()
                print(
                    f"MONITOR BT={sample['bt']:.2f} ET={sample['et']:.2f} "
                    f"heater={sample['heater']:.0f} fan={sample['fan']:.0f}",
                    flush=True,
                )
            except RuntimeError:
                print(
                    "Waiting for fresh connected BLE telemetry; no control commands sent.",
                    flush=True,
                )
            next_print = time.monotonic() + 5
        await asyncio.sleep(1)


def traced_machine(machine_type, journal: Journal, allow_control: bool):
    class TracedMachine(machine_type):
        async def send_command(self, client, command: str) -> bool:
            if not allow_control:
                journal.record("ble_write_blocked", command=command)
                return False
            started = time.time()
            result = await super().send_command(client, command)
            journal.record(
                "ble_write",
                command=command,
                success=result,
                write_started_wall_s=self.last_command_time,
                call_started_wall_s=started,
                returned_wall_s=time.time(),
                device_address=str(client.address),
            )
            return result

    return TracedMachine()


async def bridge(args, journal: Journal) -> None:
    sys.path.insert(0, str(args.bridge_repo.resolve()))
    from src.ble_client import BLEClient
    from src.machine import Machine
    from src.websocket_server import WebSocketServer

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    server = WebSocketServer(port=args.port)
    client = BLEClient(
        traced_machine(Machine, journal, args.allow_control), device_name_prefix=args.device_prefix
    )
    server.set_ble_client(client)
    journal.record("bridge_started", port=args.port, device_prefix=args.device_prefix)
    try:
        await asyncio.gather(server.start(), client.run())
    finally:
        await server.stop()
        await client.stop()


async def main_async(args, journal: Journal) -> None:
    if args.mode == "bridge":
        await bridge(args, journal)
        return
    async with websockets.connect(args.url) as socket:
        session = Session(socket, journal)
        reader = asyncio.create_task(session.receive())
        try:
            if args.mode == "monitor":
                await monitor(session, args.duration)
            elif args.mode == "run":
                await run_profile(session, json.loads(args.profile.read_text()))
        finally:
            reader.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await reader


def main() -> None:
    parser = argparse.ArgumentParser(
        description="H7 empty-chamber bench connection, monitor and runner"
    )
    parser.add_argument("mode", choices=("bridge", "monitor", "run"))
    parser.add_argument("--url", default="ws://localhost:8080")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--bridge-repo",
        type=Path,
        default=DEFAULT_BRIDGE,
        help="checkout of markusyeo/artisan-hamid-h7 (used by the bridge mode)",
    )
    parser.add_argument("--device-prefix", default="MATCHBOX")
    parser.add_argument(
        "--allow-control",
        action="store_true",
        help="Allow bridge BLE control writes; bridge defaults to observation only",
    )
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--duration", type=float, default=3600)
    parser.add_argument("--empty-chamber", action="store_true")
    parser.add_argument("--attended", action="store_true")
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()
    if args.mode == "run" and not (args.profile and args.empty_chamber and args.attended):
        parser.error("run requires --profile, --empty-chamber and --attended")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    journal = Journal(args.log or HERE / "runs" / f"{args.mode}-{stamp}.jsonl")
    print(f"Journal: {journal.path}", flush=True)
    try:
        asyncio.run(main_async(args, journal))
    except KeyboardInterrupt:
        print("Interrupted.", flush=True)
    except Exception as error:
        journal.record("failed", error=str(error))
        raise SystemExit(str(error)) from error
    finally:
        journal.file.close()


if __name__ == "__main__":
    main()
