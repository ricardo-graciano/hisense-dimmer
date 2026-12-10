"""Teste interativo de t_dimmer para a unidade identificada no diagnóstico."""

import asyncio
import fcntl
import json
import logging
import os
import sys
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path
from typing import TextIO
from uuid import uuid4

from aiohttp import ClientError
from connectlife.api import ConnectLifeApi, LifeConnectAuthError, LifeConnectError


ESTADOS = ("aceso", "apagado")
PASTA = Path(os.environ.get("HISENSE_DIAGNOSTICOS", Path(__file__).resolve().parent / ".private" / "diagnosticos"))


def registrar(arquivo: TextIO, **dados: str) -> None:
    dados["hora"] = datetime.now(timezone.utc).isoformat()
    arquivo.write(json.dumps(dados) + "\n")
    arquivo.flush()
    os.fsync(arquivo.fileno())


def observar(pergunta: str) -> str:
    while True:
        resposta = input(f"{pergunta} [aceso/apagado ou Enter para parar] ").strip().lower()
        if resposta in (*ESTADOS, ""):
            return resposta
        print("Digite aceso ou apagado.")


async def testar(api: ConnectLifeApi, referencia: dict[str, str], arquivo: TextIO) -> None:
    async with asyncio.timeout(60):
        aparelhos = await api.get_appliances_json()
    for chave in ("deviceId", "puid"):
        valor = referencia.get(chave)
        if not isinstance(valor, str) or not valor.strip() or sum(a.get(chave) == valor for a in aparelhos) != 1:
            raise SystemExit("A referência local não corresponde a uma única unidade nesta conta.")
    if not any(a.get("deviceId") == referencia["deviceId"] and a.get("puid") == referencia["puid"]
               and a.get("deviceTypeCode") == "009" and a.get("deviceFeatureCode") == "105"
               for a in aparelhos):
        raise SystemExit("A identidade e a variante da unidade divergem do inventário.")

    observacoes: dict[tuple[str, str], str] = {}
    for valor in ("1", "0", "1", "0"):
        anteriores = [antes for v, antes in observacoes if v == valor]
        if anteriores:
            necessario = next(e for e in ESTADOS if e not in anteriores)
            print(f"Para verificar se {valor} define um estado ou apenas alterna a luz, "
                  f"comece com o display {necessario}. Se preciso, use só o botão de luz do controle.")
        antes = observar(f"Próximo teste: t_dimmer={valor}. Como está o display agora?")
        if not antes or antes in anteriores:
            print("Teste encerrado. As observações já feitas foram salvas.")
            return
        if input(f"Digite enviar para testar apenas t_dimmer={valor} agora: ").strip().lower() != "enviar":
            return
        registrar(arquivo, etapa="tentativa", valor=valor, antes=antes)
        try:
            async with asyncio.timeout(30):
                await api.update_appliance(referencia["puid"], {"t_dimmer": valor})
        except (ClientError, LifeConnectError, TimeoutError):
            registrar(arquivo, etapa="sem_confirmacao", valor=valor)
            print("O gateway não confirmou a tentativa. Confira o display. O teste parou aqui.")
            depois = observar("Como ficou o display?")
            if depois:
                registrar(arquivo, etapa="observacao_sem_aceite", valor=valor, antes=antes, depois=depois)
            return
        registrar(arquivo, etapa="aceito", valor=valor)
        depois = observar("O gateway aceitou. Observe o display até estabilizar. Como ficou?")
        if not depois:
            return
        registrar(arquivo, etapa="observado", valor=valor, antes=antes, depois=depois)
        observacoes[valor, antes] = depois
        print(f"Registrado: {valor}, de {antes} para {depois}.")
    for valor in ("1", "0"):
        print(f"Com {valor}: aceso → {observacoes[valor, 'aceso']}, "
              f"apagado → {observacoes[valor, 'apagado']}.")


def main() -> None:
    if not sys.stdin.isatty():
        raise SystemExit("Abra o teste no Terminal.")
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    referencias = list(PASTA.glob("leitura-*/referencia-privada.json"))
    if len(referencias) != 1:
        raise SystemExit("É preciso identificar uma única referência local antes de testar.")
    referencia = json.loads(referencias[0].read_text())
    with (PASTA / "teste-fisico.lock").open("a") as trava:
        try:
            fcntl.flock(trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Já existe um teste aberto no Terminal.") from None
        print("Teste do display do Hisense 009-105. Use a conta do diagnóstico.")
        api = ConnectLifeApi(input("E-mail ConnectLife: ").strip(), getpass("Senha ConnectLife: "))
        with (PASTA / f"teste-fisico-{uuid4().hex}.jsonl").open("x") as arquivo:
            try:
                asyncio.run(testar(api, referencia, arquivo))
            except LifeConnectAuthError:
                registrar(arquivo, etapa="login_recusado")
                raise SystemExit("O ConnectLife recusou o login.") from None
            except (ClientError, LifeConnectError, TimeoutError):
                registrar(arquivo, etapa="falha_inventario")
                raise SystemExit("Falha na consulta da unidade.") from None
            except (EOFError, KeyboardInterrupt):
                raise SystemExit("Teste interrompido.") from None


if __name__ == "__main__":
    main()
