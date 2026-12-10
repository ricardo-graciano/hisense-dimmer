"""Inventário local de leitura para o Hisense AS-09TW2RLDTT00."""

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


async def inventariar(api: ConnectLifeApi, pasta: Path) -> None:
    async with asyncio.timeout(60):
        aparelhos = await api.get_appliances_json()
    candidatos = [
        a for a in aparelhos
        if a.get("deviceTypeCode") == "009" and a.get("deviceFeatureCode") == "105"
    ]
    if not candidatos:
        print("Nenhum aparelho 009-105 encontrado. Confira a conta e o modelo no aplicativo.")
        return

    for indice, aparelho in enumerate(candidatos, 1):
        print(indice, ascii(aparelho.get("deviceNickName")), ascii(aparelho.get("roomName")))
    escolha = input("Confira nome e cômodo no app e o modelo AS-09TW2RLDTT00 na etiqueta. "
                    "Digite o número apenas se reconhecer a unidade com certeza (Enter cancela): ")
    if escolha not in {str(i) for i in range(1, len(candidatos) + 1)}:
        print("Seleção cancelada.")
        return
    unidade = candidatos[int(escolha) - 1]
    referencia = {chave: unidade.get(chave) for chave in ("deviceId", "puid")}
    for chave, valor in referencia.items():
        if not isinstance(valor, str) or not valor.strip() or sum(
            a.get(chave) == valor for a in aparelhos
        ) != 1:
            print("A conta retornou um identificador ausente ou ambíguo.")
            return

    # O dump oficial escreve no diretório atual e nomeia pelo tipo e feature.
    pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
    destino = Path(mkdtemp(prefix="leitura-", dir=pasta))
    (destino / "referencia-privada.json").write_text(json.dumps(referencia), encoding="utf-8")
    relatorio: dict[str, Any] = {
        chave: valor for chave, valor in unidade.items()
        if chave in {"deviceTypeCode", "deviceFeatureCode", "statusList"}
        or any(s in chave.lower() for s in ("firmware", "version", "module", "model"))
    }
    anterior = Path.cwd()
    try:
        os.chdir(destino)
        dump_json([relatorio])
    finally:
        os.chdir(anterior)
    estado = unidade.get("statusList")
    presenca = ("presente" if "t_dimmer" in estado else "ausente") if isinstance(estado, dict) else "indisponível"
    print(f"Resumo para o chat: unidade reconhecida, variante 009-105, t_dimmer no status: {presenca}.")
    print(f"Arquivos privados em {destino}. Mantenha os arquivos no Mac.")


def main() -> None:
    if not sys.stdin.isatty():
        raise SystemExit("Abra o diagnóstico em um Terminal interativo.")
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    api = ConnectLifeApi(input("E-mail ConnectLife: ").strip(), getpass("Senha ConnectLife: "))
    pasta = Path(os.environ.get("HISENSE_DIAGNOSTICOS", Path(__file__).resolve().parent / ".private" / "diagnosticos"))
    try:
        asyncio.run(inventariar(api, pasta))
    except LifeConnectAuthError:
        raise SystemExit("O ConnectLife recusou a autenticação. Confira o acesso no app.") from None
    except (LifeConnectError, ClientError, TimeoutError):
        raise SystemExit("O inventário falhou ao consultar o ConnectLife. Confira a conexão e o app.") from None


if __name__ == "__main__":
    main()
