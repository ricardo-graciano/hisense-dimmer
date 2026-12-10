import asyncio
from enum import Enum

from config import DEVICE_PIN
from services.connectlife_client import client
from services.device_registry import resolve_device


class Dimmer(Enum):
    ON = "1"
    OFF = "0"


async def access_device(command: Dimmer | None) -> None:
    api = client()
    async with asyncio.timeout(35):
        inventory = await api.get_appliances_json()
        puid = resolve_device(inventory, DEVICE_PIN.read_text().strip())
        if command is not None:
            await api.update_appliance(puid, {"t_dimmer": command.value})
