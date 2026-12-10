import asyncio
import json
from unittest.mock import AsyncMock, call

import pytest

import teste_fisico


REFERENCIA = {"puid": "puid-ficticio", "deviceId": "id-ficticio"}
UNIDADE = {**REFERENCIA, "deviceTypeCode": "009", "deviceFeatureCode": "105"}


def executar(api, respostas, pasta, monkeypatch):
    entradas = iter(respostas)
    monkeypatch.setattr("builtins.input", lambda _: next(entradas))
    with (pasta / "resultado").open("w+") as arquivo:
        asyncio.run(teste_fisico.testar(api, REFERENCIA, arquivo))
        arquivo.seek(0)
        return [json.loads(linha) for linha in arquivo]


def test_envios_isolados_e_observados(tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = [UNIDADE]
    respostas = ("aceso", "enviar", "apagado", "apagado", "enviar", "aceso",
                 "apagado", "enviar", "apagado", "aceso", "enviar", "aceso")
    registros = executar(api, respostas, tmp_path, monkeypatch)
    assert api.update_appliance.await_args_list == [
        call(REFERENCIA["puid"], {"t_dimmer": v}) for v in ("1", "0", "1", "0")
    ]
    assert len([r for r in registros if r["etapa"] == "observado"]) == 4
    assert REFERENCIA["puid"] not in str(registros)


@pytest.mark.parametrize("unidades", [[], [UNIDADE, UNIDADE], [dict(UNIDADE, deviceFeatureCode="128")]])
def test_rejeita_alvo_incorreto(unidades, tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = unidades
    with pytest.raises(SystemExit):
        executar(api, (), tmp_path, monkeypatch)
    api.update_appliance.assert_not_called()


def test_cancelamento(tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = [UNIDADE]
    assert executar(api, ("aceso", ""), tmp_path, monkeypatch) == []
    api.update_appliance.assert_not_called()


def test_timeout_sem_reenvio(tmp_path, monkeypatch):
    api = AsyncMock()
    api.get_appliances_json.return_value = [UNIDADE]
    api.update_appliance.side_effect = TimeoutError()
    registros = executar(api, ("aceso", "enviar", "apagado"), tmp_path, monkeypatch)
    assert [r["etapa"] for r in registros] == ["tentativa", "sem_confirmacao", "observacao_sem_aceite"]
    api.update_appliance.assert_awaited_once()
