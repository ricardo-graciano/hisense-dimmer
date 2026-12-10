import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from discovery import discover, read_reference


@pytest.fixture
def unit():
    return {"deviceTypeCode": "009", "deviceFeatureCode": "105", "puid": "test-puid",
            "deviceId": "test-id", "statusList": {}}


def test_private_inventory(tmp_path, monkeypatch, capsys, unit):
    api = AsyncMock()
    api.get_appliances_json.return_value = [unit]
    monkeypatch.setattr("builtins.input", lambda _: "1")
    asyncio.run(discover(api, tmp_path))
    directory, = tmp_path.iterdir()
    assert read_reference(tmp_path) == {
        "deviceId": "test-id", "puid": "test-puid"
    }
    inventory = json.loads((directory / "009-105.json").read_text())
    assert "deviceId" not in inventory and "puid" not in inventory
    output = capsys.readouterr().out
    assert "absent" in output and "test-id" not in output
    api.get_appliances_json.assert_awaited_once_with()
    api.update_appliance.assert_not_called()


@pytest.mark.parametrize("case", ["canceled", "no candidate", "duplicate id", "missing puid"])
def test_skips_invalid_selection(tmp_path, monkeypatch, unit, case):
    api = AsyncMock()
    devices = [unit]
    if case == "no candidate":
        unit["deviceFeatureCode"] = "128"
    if case == "duplicate id":
        devices.append(dict(unit, puid="other"))
    if case == "missing puid":
        del unit["puid"]
    api.get_appliances_json.return_value = devices
    monkeypatch.setattr("builtins.input", lambda _: "" if case == "canceled" else "1")
    asyncio.run(discover(api, tmp_path))
    assert not list(tmp_path.iterdir())
    api.update_appliance.assert_not_called()


def test_reads_existing_private_reference(tmp_path):
    old_directory = tmp_path / "leitura-example"
    old_directory.mkdir()
    reference = {"deviceId": "test-id", "puid": "test-puid"}
    (old_directory / "referencia-privada.json").write_text(json.dumps(reference))
    assert read_reference(tmp_path) == reference

    new_directory = tmp_path / "reading-example"
    new_directory.mkdir()
    (new_directory / "private-reference.json").write_text(json.dumps(reference))
    with pytest.raises(SystemExit, match="exactly one device reference"):
        read_reference(tmp_path)
