import asyncio
import json
import os
import re
import secrets
from threading import Lock
from time import monotonic

from aiohttp import ClientError
from connectlife.api import LifeConnectAuthError, LifeConnectError
from firebase_functions import https_fn, logger

from config import EMAIL, MODEL, PASSWORD, REGION, TOKEN
from services.connectlife_client import ConfigurationUnavailable
from services.device_registry import DeviceUnavailable
from services.dimmer_service import Dimmer, access_device

ROUTES = {"/health": "GET", "/devices": "GET", "/dimmer/on": "POST", "/dimmer/off": "POST"}
COMMANDS = {"/dimmer/on": Dimmer.ON, "/dimmer/off": Dimmer.OFF}
EMPTY_JSON_OBJECT = re.compile(rb"[ \t\r\n]*\{[ \t\r\n]*\}[ \t\r\n]*")
MAX_EMPTY_OBJECT_BYTES = 1024
lock = Lock()
last_command: Dimmer | None = None
last_finished = 0.0


def reply(status: int, data: dict, **headers: str) -> https_fn.Response:
    return https_fn.Response(json.dumps(data), status=status, mimetype="application/json",
                            headers={"Cache-Control": "no-store", **headers})


def authorized(header: str) -> bool:
    scheme, _, supplied = header.partition(" ")
    expected = TOKEN.value
    return bool(expected and scheme.lower() == "bearer" and supplied and
                secrets.compare_digest(expected.encode(), supplied.encode()))


def valid_body(request: https_fn.Request) -> bool:
    if request.path in COMMANDS and request.is_json:
        body = request.stream.read(MAX_EMPTY_OBJECT_BYTES + 1)
        return not body or (len(body) <= MAX_EMPTY_OBJECT_BYTES and EMPTY_JSON_OBJECT.fullmatch(body) is not None)
    return not request.stream.read(1)


def handle(request: https_fn.Request) -> https_fn.Response:
    global last_command, last_finished
    path = request.path
    if path not in ROUTES:
        return reply(404, {"error": "not_found"})
    if request.method != ROUTES[path]:
        return reply(405, {"error": "method_not_allowed"}, Allow=ROUTES[path])
    if path != "/health":
        if not TOKEN.value:
            return reply(503, {"error": "configuration_unavailable"})
        if not authorized(request.headers.get("Authorization", "")):
            return reply(401, {"error": "unauthorized"}, **{"WWW-Authenticate": "Bearer"})
    if request.query_string or not valid_body(request):
        return reply(400, {"error": "expected_empty_request"})
    if path == "/health":
        return reply(200, {"status": "ok"})
    command = COMMANDS.get(path)
    if not lock.acquire(blocking=False):
        return reply(429, {"error": "busy"}, **{"Retry-After": "2"})
    try:
        if command and command == last_command and monotonic() - last_finished < 2:
            return reply(429, {"error": "duplicate_request"}, **{"Retry-After": "2"})
        try:
            asyncio.run(access_device(command))
        finally:
            if command:
                last_command, last_finished = command, monotonic()
        if command is None:
            return reply(200, {"devices": [{"model": MODEL}]})
        logger.info("display_command_accepted", command=command.name.lower())
        return reply(200, {"success": True, "command": f"dimmer_{command.name.lower()}", "device": MODEL})
    finally:
        lock.release()


@https_fn.on_request(region=REGION, min_instances=0, max_instances=1, concurrency=1,
                     cpu="gcf_gen1", memory=256, timeout_sec=45, invoker="public",
                     service_account=f"hisense-dimmer@{os.environ.get('GCLOUD_PROJECT', 'unconfigured')}.iam.gserviceaccount.com",
                     secrets=[EMAIL, PASSWORD, TOKEN])
def hisense_display(request: https_fn.Request) -> https_fn.Response:
    try:
        return handle(request)
    except (DeviceUnavailable, ConfigurationUnavailable, TimeoutError):
        logger.warn("display_service_unavailable")
        return reply(503, {"error": "service_unavailable"})
    except LifeConnectAuthError:
        logger.warn("connectlife_login_failed")
        return reply(502, {"error": "upstream_failure"})
    except (LifeConnectError, ClientError) as error:
        if getattr(error, "status", None) == 429:
            return reply(429, {"error": "rate_limited"})
        logger.warn("connectlife_request_failed")
        return reply(502, {"error": "upstream_failure"})
    except Exception:
        logger.error("unexpected_display_service_error")
        return reply(500, {"error": "internal_error"})
