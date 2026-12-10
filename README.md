# Hisense Dimmer

API em Python 3.13 para acender e apagar o display do ar-condicionado Hisense AS-09TW2RLDTT00 pelo iPhone. Um atalho da Siri faz um POST autenticado para uma Cloud Function de 2ª geração, que envia a propriedade `t_dimmer` pela biblioteca não oficial [connectlife](https://github.com/oyvindwe/connectlife).

## Compatibilidade

Os testes físicos em uma unidade com tipo `009` e feature `105` confirmaram que o texto `"1"` acende o display e `"0"` apaga. Cada valor foi testado com o display inicialmente aceso e apagado. A unidade não informa `t_dimmer` entre suas propriedades de leitura. HTTP 200 indica que o gateway aceitou o comando. Outras variantes podem interpretar os valores de forma diferente. [Relato sobre a variante 009-128](https://github.com/oyvindwe/connectlife-ha/issues/625)

## Preparar e testar

Na raiz do repositório, em macOS ou Linux, execute:

```sh
python3.13 -m venv functions/venv
source functions/venv/bin/activate
python -m pip install -r functions/requirements.txt pytest
python -m pytest -q
```

Os testes automatizados usam um cliente simulado. Para identificar sua própria unidade, rode `python descoberta.py`. Informe as credenciais no prompt e confira o modelo, o nome e o cômodo antes de selecionar. O inventário e a referência com o Device ID e o PUID ficam em `.private/diagnosticos/`. Para o teste físico, execute `python teste_fisico.py` com o display visível. Cada envio exige confirmação.

Depois de validar os comandos na sua unidade, gere a referência do deploy na raiz do repositório, com o ambiente virtual ativo:

```sh
PYTHONPATH=functions python - <<'PY'
import json
from pathlib import Path
from services.device_registry import identity_digest

references = list(Path(".private/diagnosticos").glob("leitura-*/referencia-privada.json"))
if len(references) != 1:
    raise SystemExit("É preciso identificar uma única referência antes de continuar.")
device = json.loads(references[0].read_text())
pin = identity_digest(device["deviceId"], device["puid"])
Path("functions/device.sha256").write_text(pin + "\n")
PY
```

A função valida esse hash e a variante contra o inventário da conta a cada comando. Para cadastrar outra unidade, repita a identificação e o teste físico antes de substituir o hash e republicar.

## Deploy no Firebase

Use um projeto Firebase com faturamento Blaze ativo. Na configuração incluída, a região é São Paulo, com zero instâncias mínimas, uma máxima e concorrência um. Configure um alerta de orçamento de acordo com o uso esperado. [Documentação do Firebase](https://firebase.google.com/docs/functions/get-started)

1. Com a CLI do Firebase instalada, execute `firebase login` e `firebase use --add` para selecionar seu projeto.
2. No IAM do projeto, crie a conta de serviço `hisense-dimmer@SEU_PROJETO.iam.gserviceaccount.com`. A identidade que publica a função precisa poder utilizar essa conta.
3. Cadastre os três secrets abaixo pelos prompts da CLI. Para `API_ACCESS_TOKEN`, use um valor aleatório longo. Conceda à conta de execução o papel `roles/secretmanager.secretAccessor` em cada um dos três secrets.
4. Com `functions/device.sha256` presente e os testes passando, publique a função.

```sh
firebase functions:secrets:set CONNECTLIFE_EMAIL
firebase functions:secrets:set CONNECTLIFE_PASSWORD
firebase functions:secrets:set API_ACCESS_TOKEN
firebase deploy --only functions:hisense-dimmer:hisense_display
```

## API

Acrescente o caminho ao URL HTTPS da função informado pelo deploy.

| Método | Caminho | Autenticação | Resultado |
|---|---|---|---|
| GET | `/health` | Pública | Retorna `{"status":"ok"}` sem consultar o aparelho |
| GET | `/devices` | Bearer | Confere a unidade autorizada e retorna seu modelo |
| POST | `/dimmer/off` | Bearer | Apaga o display |
| POST | `/dimmer/on` | Bearer | Acende o display |

Os POSTs aceitam corpo vazio ou um objeto JSON sem campos. O cliente não escolhe o aparelho. A função rejeita parâmetros na URL e devolve `401` quando o token é inválido.

## Atalhos e Siri

Para acrescentar o comando a uma rotina existente, edite-a no app Atalhos. Adicione **Obter Conteúdo do URL**, use o endereço da função seguido de `/dimmer/off` e escolha **POST**. No cabeçalho `Authorization`, informe `Bearer`, um espaço e seu token pessoal. Em **Corpo da solicitação**, selecione **JSON** e deixe a lista sem campos. Use `/dimmer/on` para acender o display.
