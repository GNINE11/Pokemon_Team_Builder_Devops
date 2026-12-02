# Pokémon Service

Consulta Pokémon e tipos da PokéAPI e expõe os contratos descritos na
[especificação do projeto](../docs/ESPECIFICACAO.md#34-contratos-da-api).

## Execução local

Na raiz do repositório:

```bash
cd pokemon-service
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

| Variável | Padrão | Uso |
|---|---|---|
| `POKEAPI_BASE_URL` | `https://pokeapi.co/api/v2` | URL base usada pelo cliente HTTP. |
| `POKEAPI_TIMEOUT_SECONDS` | `2` | Timeout por operação de rede do HTTPX, em segundos. |
| `CACHE_TTL_SECONDS` | `21600` | Tempo de expiração do cache, em segundos. |

O cache armazena até 500 entradas por processo. A readiness indica que o cliente e o cache
foram inicializados. Os endpoints de saúde continuam respondendo durante falhas da PokéAPI.

## Docker

Na raiz do repositório:

```bash
docker build -t pokemon-service:dev ./pokemon-service
docker run --rm -p 127.0.0.1:8001:8001 pokemon-service:dev
```

O container precisa de saída HTTPS para consultar a PokéAPI. A rede interna do Compose atual
bloqueia essa saída. Use a execução independente até o ajuste de integração.

## Consultas

Abra o [Swagger](http://127.0.0.1:8001/docs) ou use:

```bash
curl 'http://127.0.0.1:8001/api/pokemon?limit=2&offset=0'
curl http://127.0.0.1:8001/api/pokemon/charizard
curl http://127.0.0.1:8001/api/types
curl http://127.0.0.1:8001/api/types/fire
curl http://127.0.0.1:8001/health/ready
```

## Testes

No diretório `pokemon-service/`, com o ambiente virtual ativo:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest --cov=app --cov-report=term-missing
ruff check .
ruff format --check .
```

Os testes simulam a PokéAPI com o `MockTransport` do HTTPX.
