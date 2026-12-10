"""Discover a Hisense AS-09TW2RLDTT00 on a ConnectLife account."""

import asyncio
import json
import logging
import os
import sys
from getpass import getpass
from pathlib import Path
from tempfile import mkdtemp
from typing import Any

from aiohttp import ClientError
from connectlife.api import ConnectLifeApi, LifeConnectAuthError, LifeConnectError
from connectlife.dump import dump_json


def diagnostics_directory() -> Path:
    # Honor the directory configured by earlier versions of the CLI.
    configured = os.environ.get("HISENSE_DIAGNOSTICS") or os.environ.get("HISENSE_DIAGNOSTICOS")
    if configured:
        return Path(configured)
    private = Path(__file__).resolve().parent / ".private"
    legacy = private / "diagnosticos"
    return legacy if legacy.is_dir() else private / "diagnostics"


def read_reference(directory: Path) -> dict[str, str]:
    references = [
        *directory.glob("reading-*/private-reference.json"),
        *directory.glob("leitura-*/referencia-privada.json"),
    ]
    if len(references) != 1:
        raise SystemExit("Select exactly one device reference before continuing.")
    return json.loads(references[0].read_text(encoding="utf-8"))


async def discover(api: ConnectLifeApi, directory: Path) -> None:
    async with asyncio.timeout(60):
        devices = await api.get_appliances_json()
    candidates = [
        device for device in devices
        if device.get("deviceTypeCode") == "009" and device.get("deviceFeatureCode") == "105"
    ]
    if not candidates:
        print("No 009-105 device found. Check the account and model in the ConnectLife app.")
        return

    for index, device in enumerate(candidates, 1):
        print(index, ascii(device.get("deviceNickName")), ascii(device.get("roomName")))
    selection = input(
        "Check the name and room in the app and the AS-09TW2RLDTT00 model on the label. "
        "Enter the device number only if you recognize it, or press Enter to cancel: "
    )
    if selection not in {str(i) for i in range(1, len(candidates) + 1)}:
        print("Selection canceled.")
        return
    selected = candidates[int(selection) - 1]
    reference = {key: selected.get(key) for key in ("deviceId", "puid")}
    for key, value in reference.items():
        if not isinstance(value, str) or not value.strip() or sum(
            device.get(key) == value for device in devices
        ) != 1:
            print("The account returned a missing or ambiguous device identifier.")
            return

    # The SDK writes its dump to the current directory using the type and feature codes.
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    destination = Path(mkdtemp(prefix="reading-", dir=directory))
    (destination / "private-reference.json").write_text(json.dumps(reference), encoding="utf-8")
    report: dict[str, Any] = {
        key: value for key, value in selected.items()
        if key in {"deviceTypeCode", "deviceFeatureCode", "statusList"}
        or any(field in key.lower() for field in ("firmware", "version", "module", "model"))
    }
    original_directory = Path.cwd()
    try:
        os.chdir(destination)
        dump_json([report])
    finally:
        os.chdir(original_directory)
    status = selected.get("statusList")
    presence = "unavailable"
    if isinstance(status, dict):
        presence = "present" if "t_dimmer" in status else "absent"
    print(f"Device identified: variant 009-105. t_dimmer in reported status: {presence}.")
    print(f"Private files saved to {destination}. Keep them on this computer.")


def main() -> None:
    if not sys.stdin.isatty():
        raise SystemExit("Open discovery in an interactive terminal.")
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    api = ConnectLifeApi(input("ConnectLife email: ").strip(), getpass("ConnectLife password: "))
    try:
        asyncio.run(discover(api, diagnostics_directory()))
    except LifeConnectAuthError:
        raise SystemExit("ConnectLife rejected the login. Check your credentials in the app.") from None
    except (LifeConnectError, ClientError, TimeoutError):
        raise SystemExit("Could not retrieve the inventory. Check your connection and the app.") from None


if __name__ == "__main__":
    main()
