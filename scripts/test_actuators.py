"""Run explicitly supervised output trials on a live local gateway."""

import argparse
from getpass import getpass
from time import perf_counter

import httpx

from check_hardware import settings
from lab_records import open_run, record, write_json

TRIALS = (
    ("living_room", "fan", "on", {}, "living-room fan starts and stops"),
    ("living_room", "led", "on", {}, "living-room LED turns on and off"),
    ("bedroom", "fan", "on", {}, "bedroom fan starts and stops"),
    ("bedroom", "rgb_led", "color", {"color": "#0088FF", "brightness": 30}, "all four bedroom pixels change and turn off"),
)


def confirmed(client, room, device, action, params):
    started = perf_counter()
    reply = client.post("/api/control", json={
        "room": room, "device": device, "action": action, "params": params,
    })
    reply.raise_for_status()
    answer = reply.json()
    return {
        "room": room, "device": device, "action": action, "command_id": answer.get("command_id"),
        "confirmed": answer.get("status") == "acknowledged" and answer.get("confirmation") == "firmware_output",
        "status": answer.get("status") or "failed",
        "local_http_round_trip_ms": round((perf_counter() - started) * 1000, 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="Local gateway HTTP port")
    parser.add_argument("--rounds", type=int, choices=range(1, 11), metavar="1–10", default=1,
                        help="Repeat the four supervised load trials")
    args = parser.parse_args()
    config = settings()
    token = config.get("GATEWAY_OPERATOR_TOKEN") or config.get("GATEWAY_ADMIN_TOKEN") or getpass("Gateway operator token: ")
    row_results = []
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", trust_env=False, timeout=4,
                          headers={"Authorization": f"Bearer {token}"}) as client:
            health = client.get("/health")
            health.raise_for_status()
            status = health.json()
            if status.get("mock_serial") is not False or not status.get("coordinator"):
                parser.error("Connect a physical coordinator before the supervised trial")
            rooms = client.get("/api/rooms")
            rooms.raise_for_status()
            if not all(rooms.json().get(room, {}).get("online") for room in ("living_room", "bedroom")):
                parser.error("Both room nodes must be online")
            run = open_run("hardware", status["coordinator"].get("firmware"))
            try:
                for index, (room, device, action, params, observation) in enumerate(TRIALS * args.rounds, 1):
                    if input(f"Keep the output in view. Type RUN to test and then turn off {room}.{device}: ") != "RUN":
                        break
                    result = {"trial": index, "expected": observation, "observed": False}
                    row_results.append(result)
                    try:
                        result["on"] = confirmed(client, room, device, action, params)
                        if result["on"]["confirmed"]:
                            result["on_observed"] = input("Did the load physically activate as requested? [y/N] ").lower() == "y"
                    finally:
                        result["off"] = confirmed(client, room, device, "off", {})
                    if result["off"]["confirmed"]:
                        result["off_observed"] = input("Did the load physically stop? [y/N] ").lower() == "y"
                    result["observed"] = bool(result.get("on_observed") and result.get("off_observed"))
                    if not result["observed"]:
                        print("Trial did not pass. Confirm the load is safe at the board before proceeding.")
                        break
            finally:
                total = len(TRIALS) * args.rounds
                passed = len(row_results) == total and all(row["observed"] for row in row_results)
                write_json(run / "load-observations.json", row_results)
                record(run, "LOAD01", "PASS" if passed else "FAIL" if row_results else "SKIPPED",
                       f"{sum(row['observed'] for row in row_results)}/{total} physical outputs confirmed",
                       evidence="load-observations.json", operator=True)
                print(f"Evidence saved in {run}")
    except httpx.HTTPError:
        parser.error("Gateway request failed. If a trial was active, check and safely stop the output at the board.")
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
