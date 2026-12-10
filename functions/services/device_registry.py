import hashlib
import json
from typing import Any

from config import MODEL


class DeviceUnavailable(Exception):
    pass


def identity_digest(device_id: str, puid: str) -> str:
    pair = json.dumps([device_id, puid], ensure_ascii=False).encode()
    return hashlib.sha256(pair).hexdigest()


def resolve_device(inventory: list[dict[str, Any]], pin: str) -> str:
    for appliance in inventory:
        device_id, puid = appliance.get("deviceId"), appliance.get("puid")
        if not all(isinstance(v, str) and v.strip() for v in (device_id, puid)):
            continue
        if identity_digest(device_id, puid) != pin:
            continue
        if (appliance.get("deviceTypeCode"), appliance.get("deviceFeatureCode")) != ("009", "105"):
            break
        if appliance.get("deviceModel") not in (None, "", MODEL):
            break
        if any(sum(row.get(k) == v for row in inventory) != 1 for k, v in (
            ("puid", puid), ("deviceId", device_id)
        )):
            break
        if appliance.get("offlineState") in (0, "0"):
            break
        return puid
    raise DeviceUnavailable
