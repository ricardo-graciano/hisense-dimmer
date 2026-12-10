"""Physically verify t_dimmer on the unit selected during discovery."""

import asyncio
import fcntl
import json
import logging
import os
import sys
from datetime import datetime, timezone
from getpass import getpass
from typing import TextIO
from uuid import uuid4

from aiohttp import ClientError
from connectlife.api import ConnectLifeApi, LifeConnectAuthError, LifeConnectError

from discovery import diagnostics_directory, read_reference

DISPLAY_STATES = ("on", "off")


def record(log: TextIO, **fields: str) -> None:
    fields["timestamp"] = datetime.now(timezone.utc).isoformat()
    log.write(json.dumps(fields) + "\n")
    log.flush()
    os.fsync(log.fileno())


def observe(prompt: str) -> str:
    while True:
        answer = input(f"{prompt} [on/off, or Enter to stop] ").strip().lower()
        if answer in (*DISPLAY_STATES, ""):
            return answer
        print("Enter on or off.")


async def verify_display(api: ConnectLifeApi, reference: dict[str, str], log: TextIO) -> None:
    async with asyncio.timeout(60):
        devices = await api.get_appliances_json()
    for key in ("deviceId", "puid"):
        value = reference.get(key)
        if not isinstance(value, str) or not value.strip() or sum(device.get(key) == value for device in devices) != 1:
            raise SystemExit("The local reference must match exactly one device in this account.")
    if not any(device.get("deviceId") == reference["deviceId"] and device.get("puid") == reference["puid"]
               and device.get("deviceTypeCode") == "009" and device.get("deviceFeatureCode") == "105"
               for device in devices):
        raise SystemExit("The device identity or variant differs from the discovery record.")

    observations: dict[tuple[str, str], str] = {}
    for value in ("1", "0", "1", "0"):
        previous_states = [before for command, before in observations if command == value]
        if previous_states:
            required = next(state for state in DISPLAY_STATES if state not in previous_states)
            print(f"Start with the display {required} to check whether {value} sets its state or toggles it. "
                  "If needed, use only the light button on the remote.")
        before = observe(f"Next command: t_dimmer={value}. Is the display light on or off?")
        if not before or before in previous_states:
            print("Test ended. Your observations have been saved.")
            return
        if input(f"Type send to test t_dimmer={value} now: ").strip().lower() != "send":
            return
        record(log, stage="attempt", value=value, before=before)
        try:
            async with asyncio.timeout(30):
                await api.update_appliance(reference["puid"], {"t_dimmer": value})
        except (ClientError, LifeConnectError, TimeoutError):
            record(log, stage="unconfirmed", value=value)
            print("The gateway did not confirm the command. Check the light before ending the test.")
            after = observe("Is the display light on or off now?")
            if after:
                record(log, stage="observed_without_acknowledgment", value=value, before=before, after=after)
            return
        record(log, stage="accepted", value=value)
        after = observe("The gateway accepted the command. Once the light settles, is it on or off?")
        if not after:
            return
        record(log, stage="observed", value=value, before=before, after=after)
        observations[value, before] = after
        print(f"Recorded: {value}, from {before} to {after}.")
    for value in ("1", "0"):
        print(f"With {value}: on → {observations[value, 'on']}, off → {observations[value, 'off']}.")


def main() -> None:
    if not sys.stdin.isatty():
        raise SystemExit("Open the display test in an interactive terminal.")
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    directory = diagnostics_directory()
    reference = read_reference(directory)
    with (directory / "display-test.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("A display test is already running.") from None
        print("Hisense 009-105 display test. Sign in with the account used for discovery.")
        api = ConnectLifeApi(input("ConnectLife email: ").strip(), getpass("ConnectLife password: "))
        with (directory / f"display-test-{uuid4().hex}.jsonl").open("x") as log:
            try:
                asyncio.run(verify_display(api, reference, log))
            except LifeConnectAuthError:
                record(log, stage="login_rejected")
                raise SystemExit("ConnectLife rejected the login.") from None
            except (ClientError, LifeConnectError, TimeoutError):
                record(log, stage="inventory_failed")
                raise SystemExit("Could not retrieve the device inventory.") from None
            except (EOFError, KeyboardInterrupt):
                raise SystemExit("Test interrupted.") from None


if __name__ == "__main__":
    main()
