import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from descoberta import inventariar


@pytest.fixture
def unidade():
    return {"deviceTypeCode": "009", "deviceFeatureCode": "105", "puid": "puid-teste",
            "deviceId": "id-teste", "statusList": {}}


def test_inventario_privado(tmp_path, monkeypatch, capsys, unidade):
    api = AsyncMock()
    api.get_appliances_json.return_value = [unidade]
    monkeypatch.setattr("builtins.input", lambda _: "1")
    asyncio.run(inventariar(api, tmp_path))
    pasta, = tmp_path.iterdir()
    assert json.loads((pasta / "referencia-privada.json").read_text()) == {
        "deviceId": "id-teste", "puid": "puid-teste"
    }
    inventario = json.loads((pasta / "009-105.json").read_text())
    assert "deviceId" not in inventario and "puid" not in inventario
    saida = capsys.readouterr().out
    assert "ausente" in saida and "id-teste" not in saida
    api.get_appliances_json.assert_awaited_once_with()
    api.update_appliance.assert_not_called()


@pytest.mark.parametrize("caso", ["cancelado", "sem candidato", "id duplicado", "sem puid"])
def test_sem_referencia(tmp_path, monkeypatch, unidade, caso):
    api = AsyncMock()
    aparelhos = [unidade]
    if caso == "sem candidato":
        unidade["deviceFeatureCode"] = "128"
    if caso == "id duplicado":
        aparelhos.append(dict(unidade, puid="outro"))
    if caso == "sem puid":
        del unidade["puid"]
    api.get_appliances_json.return_value = aparelhos
    monkeypatch.setattr("builtins.input", lambda _: "" if caso == "cancelado" else "1")
    asyncio.run(inventariar(api, tmp_path))
    assert not list(tmp_path.iterdir())
    api.update_appliance.assert_not_called()
