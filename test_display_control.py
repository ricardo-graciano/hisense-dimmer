import asyncio
import json
from unittest.mock import AsyncMock, call

import pytest

import display_test


REFERENCE = {"puid": "mock-puid", "deviceId": "mock-id"}
UNIT = {**REFERENCE, "deviceTypeCode": "009", "deviceFeatureCode": "105"}


def run_verification(api, answers, directory, monkeypatch):
    inputs = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    with (directory / "result").open("w+") as log:
        asyncio.run(display_test.verify_display(api, REFERENCE, log))
        log.seek(0)
        return [json.loads(line) for line in log]


def test_commands_are_sent_and_observed_individually(tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = [UNIT]
    answers = ("on", "send", "off", "off", "send", "on",
                 "off", "send", "off", "on", "send", "on")
    records = run_verification(api, answers, tmp_path, monkeypatch)
    assert api.update_appliance.await_args_list == [
        call(REFERENCE["puid"], {"t_dimmer": v}) for v in ("1", "0", "1", "0")
    ]
    assert len([r for r in records if r["stage"] == "observed"]) == 4
    assert REFERENCE["puid"] not in str(records)


@pytest.mark.parametrize("devices", [[], [UNIT, UNIT], [dict(UNIT, deviceFeatureCode="128")]])
def test_rejects_wrong_device(devices, tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = devices
    with pytest.raises(SystemExit):
        run_verification(api, (), tmp_path, monkeypatch)
    api.update_appliance.assert_not_called()


def test_cancel(tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = [UNIT]
    assert run_verification(api, ("on", ""), tmp_path, monkeypatch) == []
    api.update_appliance.assert_not_called()


def test_timeout_without_retry(tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = [UNIT]
    api.update_appliance.side_effect = TimeoutError()
    records = run_verification(api, ("on", "send", "off"), tmp_path, monkeypatch)
    assert [r["stage"] for r in records] == ["attempt", "unconfirmed", "observed_without_acknowledgment"]
    api.update_appliance.assert_awaited_once()
